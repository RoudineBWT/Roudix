// roudix-ui-host: draws a window with pollen-toolkit (the Noctalia team's UI
// toolkit) from a widget tree sent by roudix_ui.py.
//   stdin  : one JSON command per line  {"type":"render","title":..,"page":..,"nodes":[..]}
//   stdout : one JSON event per line    {"type":"click|change|submit","id":..,"value":..}
// The toolkit is private and has no stable ABI: this is the only file that
// depends on it, and it is built from the exact pollen revision in flake.lock.
#include "core/application_identity.h"
#include "core/deferred_call.h"
#include "core/input/key_symbols.h"
#include "core/input/keybind_matcher.h"
#include "core/text_clipboard.h"
#include "core/timer_manager.h"
#include "icons/icon_resolver.h"
#include "render/animation/animation_manager.h"
#include "render/backend/render_backend.h"
#include "render/core/async_texture_cache.h"
#include "render/gl_shared_context.h"
#include "render/render_context.h"
#include "render/scene/input_dispatcher.h"
#include "ui/builders.h"
#include "ui/controls/image.h"
#include "ui/controls/input.h"
#include "ui/controls/scroll_view.h"
#include "ui/palette.h"
#include "ui/style.h"
#include "ui/toml_palette.h"
#include "ui/window_controls.h"
#include "wayland/clipboard.h"
#include "wayland/text_input_service.h"
#include "wayland/toplevel_surface.h"
#include "wayland/wayland_connection.h"

#include <algorithm>
#include <cerrno>
#include <csignal>
#include <cstdlib>
#include <filesystem>
#include <iostream>
#include <map>
#include <memory>
#include <optional>
#include <nlohmann/json.hpp>
#include <poll.h>
#include <stdexcept>
#include <string>
#include <unistd.h>
#include <wayland-client.h>

namespace {
  using json = nlohmann::json;
  namespace fs = std::filesystem;

  void emit(const json& event) { std::cout << event.dump(-1, ' ', false, json::error_handler_t::replace) << std::endl; }

  // Colors written by Noctalia or Pollen from roudix-ui.toml; toolkit default otherwise.
  class Theme {
  public:
    Theme() {
      if (const char* file = std::getenv("ROUDIX_UI_COLORS"); file != nullptr && *file != '\0') {
        m_file = file;
      } else if (const char* config = std::getenv("XDG_CONFIG_HOME"); config != nullptr && *config != '\0') {
        m_file = fs::path(config) / "roudix-ui/colors.toml";
      } else if (const char* home = std::getenv("HOME")) {
        m_file = fs::path(home) / ".config/roudix-ui/colors.toml";
      }
      setPalette(ui::defaultDarkPalette());
    }

    // True when the file changed and the palette was replaced.
    bool reload() {
      std::error_code error;
      const auto stamp = fs::last_write_time(m_file, error);
      if (error || stamp == m_stamp) {
        return false;
      }
      m_stamp = stamp;
      auto colors = ui::TomlPalette{}.load(m_file);
      if (!colors) {
        std::cerr << "roudix-ui: " << colors.error() << '\n';
        return false;
      }
      setPalette(*colors);
      setResolvedThemeLight(isLightPalette());
      return true;
    }

  private:
    fs::path m_file;
    fs::file_time_type m_stamp{};
  };

  class Window {
  public:
    Window(WaylandConnection& connection, RenderContext& render, TextInputService& textInput, std::string appId,
           json first)
        : m_connection(connection), m_render(render), m_surface(connection), m_spec(std::move(first)) {
      m_surface.setRenderContext(&render);
      m_surface.setAnimationManager(&m_animations);
      m_surface.setOpaque(true);
      m_surface.setConfigureCallback([this](auto, auto) { m_surface.requestLayout(); });
      m_surface.setScaleChangedCallback([this](auto) { m_surface.requestLayout(); });
      m_surface.setPrepareFrameCallback([this](bool, bool layout) { prepare(layout); });
      m_dispatcher.setCursorShapeCallback([this](auto serial, auto shape) { m_connection.setCursorShape(serial, shape); });
      m_dispatcher.setHoverChangeCallback([this](auto*, auto*) { m_surface.requestRedraw(); });
      connection.setPointerEventCallback([this](const auto& event) { pointer(event); });
      connection.setKeyboardEventCallback([this](const auto& event) { keyboard(event); });
      if (!m_surface.initialize(nullptr, {.width = m_spec.value("width", 720U),
                                          .height = m_spec.value("height", 640U),
                                          .minWidth = 360,
                                          .minHeight = 420,
                                          .title = m_spec.value("title", "Roudix"),
                                          .appId = appId})) {
        throw std::runtime_error("cannot open the window");
      }
      m_dispatcher.setTextInputContext(m_surface.wlSurface(), &textInput);
    }

    ~Window() {
      m_connection.setKeyboardEventCallback({});
      m_connection.setPointerEventCallback({});
      m_dispatcher.setSceneRoot(nullptr);
      m_dispatcher.setTextInputContext(nullptr, nullptr);
      m_surface.setSceneRoot(nullptr);
    }

    bool running() const { return m_surface.isRunning(); }

    // Called from the main loop only, never from a widget callback.
    void update(json spec) {
      m_spec = std::move(spec);
      m_dirty = true;
      m_surface.setTitle(m_spec.value("title", "Roudix"));
      m_surface.requestLayout();
    }

    void restyle() {
      m_dirty = true;
      m_surface.requestLayout();
    }

  private:
    void prepare(bool layout) {
      if (!m_surface.width() || !m_surface.height() || !m_render.makeCurrent(m_surface.renderTarget())) {
        return;
      }
      auto& renderer = m_surface.renderTarget().renderer();
      m_renderer = &renderer;
      if (m_dirty || !m_root) {
        build();
        layout = true;
      }
      m_controls.sync(m_surface);
      if (!layout && !m_root->layoutDirty()) {
        return;
      }
      const auto width = static_cast<float>(m_surface.width()), height = static_cast<float>(m_surface.height());
      m_root->setSize(width, height);
      m_column->setSize(width, height);
      m_column->layout(renderer);
      if (!m_focus.empty()) {
        if (const auto it = m_inputs.find(m_focus); it != m_inputs.end()) {
          m_dispatcher.setFocus(it->second->inputArea());
        }
        m_focus.clear();
      }
    }

    void build() {
      // Keep the focused field and the scroll position across re-renders of the same page.
      m_focus.clear();
      for (const auto& [id, input] : m_inputs) {
        if (m_dispatcher.focusedArea() == input->inputArea()) {
          m_focus = id;
        }
      }
      const auto page = m_spec.value("page", "");
      if (page != m_page) {
        m_page = page;
        m_scroll = {};
        m_focus.clear();
      }
      m_dispatcher.setSceneRoot(nullptr);
      m_surface.setSceneRoot(nullptr);
      m_inputs.clear();
      m_dirty = false;

      // Icon names are looked up in the session's theme, like in GTK apps.
      IconResolver::setThemeName(m_spec.value("iconTheme", ""));

      m_root = ui::box({.fill = colorSpecFromRole(ColorRole::Surface)});
      m_root->setAnimationManager(&m_animations);

      auto column = ui::column({.out = &m_column, .align = FlexAlign::Stretch, .gap = 0.F});
      auto header = ui::row({.align = FlexAlign::Center, .gap = Style::spaceSm, .paddingV = Style::spaceSm,
                             .paddingH = Style::spaceLg, .minHeight = 52.F});
      if (const auto back = m_spec.value("back", ""); !back.empty()) {
        header->addChild(ui::button({.glyph = "chevron-left", .variant = ButtonVariant::Ghost,
                                     .onClick = [back] { emit({{"type", "click"}, {"id", back}}); }}));
      }
      if (const auto icon = m_spec.value("icon", ""); !icon.empty()) {
        header->addChild(image(icon, 24.F, 24.F));
      }
      header->addChild(ui::label({.text = m_spec.value("title", "Roudix"),
                                  .font = {.size = Style::fontSizeHeader, .weight = FontWeight::SemiBold},
                                  .color = colorSpecFromRole(ColorRole::OnSurface),
                                  .flexGrow = 1.F}));
      for (const auto& node : m_spec.value("actions", json::array())) {
        header->addChild(widget(node));
      }
      auto controls = ui::row({.align = FlexAlign::Center});
      m_controls.appendTo(*controls, m_surface, {"Minimize", "Maximize", "Close"});
      header->addChild(std::move(controls));
      column->addChild(std::move(header));

      // Optional column on the left; its scroll position outlives page changes.
      auto body = ui::row({.align = FlexAlign::Stretch, .gap = 0.F, .flexGrow = 1.F});
      if (const auto side = m_spec.value("sidebar", json::array()); !side.empty()) {
        ScrollView* sideScroll = nullptr;
        body->addChild(ui::scrollView({.out = &sideScroll, .state = &m_sideScroll, .viewportPaddingH = Style::spaceSm,
                                       .viewportPaddingV = Style::spaceMd, .width = 230.F}));
        auto* entries = sideScroll->content();
        entries->setAlign(FlexAlign::Stretch);
        entries->setGap(Style::spaceSm);
        for (const auto& node : side) {
          entries->addChild(widget(node));
        }
      }
      ScrollView* scroll = nullptr;
      body->addChild(ui::scrollView({.out = &scroll, .state = &m_scroll, .viewportPaddingH = Style::spaceLg,
                                     .viewportPaddingV = Style::spaceMd, .flexGrow = 1.F}));
      column->addChild(std::move(body));
      auto* content = scroll->content();
      content->setAlign(FlexAlign::Stretch);
      content->setGap(Style::spaceMd);
      for (const auto& node : m_spec.value("nodes", json::array())) {
        content->addChild(widget(node));
      }
      if (m_spec.value("follow", false)) {
        scroll->requestScrollToBottom();
      }

      m_root->addChild(std::move(column));
      m_surface.setSceneRoot(m_root.get());
      m_dispatcher.setSceneRoot(m_root.get());
    }

    // `source` is an icon name (looked up in the XDG icon directories) or a file path.
    // A missing icon leaves a blank square, so rows stay aligned.
    std::unique_ptr<Node> image(const std::string& source, float width, float height) {
      Image* view = nullptr;
      auto node = ui::image({.out = &view, .fit = ImageFit::Contain, .width = width, .height = height});
      // Previews (not square) are decoded at twice their size, to stay sharp on scaled screens.
      const int pixels = static_cast<int>(std::max(width, height) * (width == height ? 1.F : 2.F));
      if (const auto path = m_icons.resolveImage(source, pixels); !path.empty()) {
        // Decoded on a worker thread: redraw once it is there.
        view->setAsyncReadyCallback([this] { m_surface.requestLayout(); });
        view->setSourceFile(*m_renderer, path, {.targetSize = pixels, .mipmap = true});
      }
      return node;
    }

    // Unknown types become an empty box, so a newer roudix_ui.py does not crash an older host.
    std::unique_ptr<Node> widget(const json& n) {
      const auto type = n.value("type", "");
      const auto id = n.value("id", "");
      const auto text = n.value("text", "");
      const bool enabled = n.value("enabled", true);

      if (type == "row" || type == "column" || type == "card") {
        const bool row = type == "row";
        auto box = ui::flex(row ? FlexDirection::Horizontal : FlexDirection::Vertical,
                            {.align = row ? FlexAlign::Center : FlexAlign::Stretch, .gap = Style::spaceSm});
        if (n.value("wrap", false)) {
          box->setWrap(true); // children flow onto new lines, like a GTK FlowBox
        }
        if (const float width = n.value("width", 0.F); width > 0.F) {
          box->setMinWidth(width);
          box->setMaxWidth(width);
        }
        if (type == "card") {
          box->setCardStyle();
          box->setPadding(Style::cardPadding);
        }
        for (const auto& child : n.value("nodes", json::array())) {
          box->addChild(widget(child));
        }
        return box;
      }
      if (type == "label") {
        const auto style = n.value("style", "body");
        TextFont font{.size = style == "heading"   ? Style::fontSizeTitle
                              : style == "caption" ? Style::fontSizeCaption
                                                   : Style::fontSizeBody};
        if (style == "heading") {
          font.weight = FontWeight::SemiBold;
        }
        const auto role = style == "error"     ? ColorRole::Error
                          : style == "caption" ? ColorRole::OnSurfaceVariant
                                               : ColorRole::OnSurface;
        return ui::label({.text = text, .font = font, .color = colorSpecFromRole(role), .maxLines = 500,
                          .flexGrow = n.value("grow", false) ? 1.F : 0.F});
      }
      if (type == "image") {
        const float size = n.value("size", 32.F);
        return image(n.value("source", ""), size, n.value("height", size));
      }
      if (type == "glyph") {
        return ui::glyph({.glyph = n.value("name", ""),
                          .glyphSize = n.value("size", 20.F),
                          .color = colorSpecFromRole(ColorRole::OnSurface)});
      }
      if (type == "button") {
        const auto glyph = n.value("glyph", "");
        const auto variant = n.value("variant", "secondary");
        return ui::button({.text = text.empty() ? std::nullopt : std::optional<std::string>(text),
                           .glyph = glyph.empty() ? std::nullopt : std::optional<std::string>(glyph),
                           .enabled = enabled,
                           .contentAlign = n.value("align", "") == "start"
                                               ? std::optional<ButtonContentAlign>(ButtonContentAlign::Start)
                                               : std::nullopt,
                           .variant = variant == "primary"       ? ButtonVariant::Primary
                                      : variant == "destructive" ? ButtonVariant::Destructive
                                      : variant == "ghost"       ? ButtonVariant::Ghost
                                                                 : ButtonVariant::Secondary,
                           .onClick = [id] { emit({{"type", "click"}, {"id", id}}); }});
      }
      if (type == "toggle") {
        return ui::toggle({.checked = n.value("value", false),
                           .enabled = enabled,
                           .onChange = [id](bool on) { emit({{"type", "change"}, {"id", id}, {"value", on}}); }});
      }
      if (type == "input") {
        Input* input = nullptr;
        auto node = ui::input({.out = &input,
                               .value = n.value("value", ""),
                               .placeholder = n.value("placeholder", ""),
                               .passwordMode = n.value("password", false),
                               .enabled = enabled,
                               .flexGrow = n.value("grow", false) ? 1.F : 0.F,
                               .onChange = [id](const std::string& v) {
                                 emit({{"type", "change"}, {"id", id}, {"value", v}});
                               },
                               .onSubmit = [id](const std::string& v) {
                                 emit({{"type", "submit"}, {"id", id}, {"value", v}});
                               }});
        m_inputs[id] = input;
        return node;
      }
      if (type == "segmented") {
        std::vector<ui::SegmentedOption> options;
        for (const auto& option : n.value("options", json::array())) {
          options.push_back({option.get<std::string>(), {}, {}});
        }
        return ui::segmented({.options = std::move(options),
                              .selectedIndex = n.value("value", std::size_t{0}),
                              .enabled = enabled,
                              .onChange = [id](std::size_t i) {
                                emit({{"type", "change"}, {"id", id}, {"value", i}});
                              }});
      }
      return ui::box({});
    }

    void pointer(const PointerEvent& event) {
      if (event.surface != m_surface.wlSurface()) {
        return;
      }
      const auto x = static_cast<float>(event.sx), y = static_cast<float>(event.sy);
      switch (event.type) {
      case PointerEvent::Type::Enter:
        m_dispatcher.pointerEnter(x, y, event.serial);
        break;
      case PointerEvent::Type::Leave:
        m_dispatcher.pointerLeave();
        break;
      case PointerEvent::Type::Motion:
        m_dispatcher.pointerMotion(x, y, event.serial);
        break;
      case PointerEvent::Type::Button:
        m_dispatcher.pointerButton(x, y, event.button, event.pressed, event.serial, event.time, event.touch);
        break;
      case PointerEvent::Type::Axis:
        m_dispatcher.pointerAxis(x, y, event.axis, event.axisSource, event.axisValue, event.axisDiscrete,
                                 event.axisValue120, event.axisLines, event.axisGestureSerial);
        break;
      }
      if (m_root && m_root->layoutDirty()) {
        m_surface.requestLayout();
      }
    }

    void keyboard(const KeyboardEvent& e) {
      if (m_connection.lastKeyboardSurface() != m_surface.wlSurface()) {
        return;
      }
      if (e.pressed && !e.preedit && KeySymbol::isTab(e.sym)) {
        m_dispatcher.cycleTabFocus((e.modifiers & KeyMod::Shift) != 0);
      } else {
        m_dispatcher.keyEvent(e.sym, e.utf32, e.modifiers, e.pressed, e.preedit);
      }
      if (m_root && m_root->layoutDirty()) {
        m_surface.requestLayout();
      }
    }

    WaylandConnection& m_connection;
    RenderContext& m_render;
    AnimationManager m_animations;
    Renderer* m_renderer = nullptr;
    IconResolver m_icons;
    ToplevelSurface m_surface;
    InputDispatcher m_dispatcher;
    ui::WindowControls m_controls;
    ScrollViewState m_scroll;
    ScrollViewState m_sideScroll;
    std::unique_ptr<Box> m_root;
    Flex* m_column = nullptr;
    std::map<std::string, Input*> m_inputs;
    std::string m_focus;
    std::string m_page;
    json m_spec;
    bool m_dirty = true;
  };

  // Splits stdin into lines without blocking the Wayland loop.
  struct Commands {
    std::string buffer;
    bool open = true;

    void read() {
      char chunk[4096];
      const auto n = ::read(STDIN_FILENO, chunk, sizeof(chunk));
      if (n > 0) {
        buffer.append(chunk, static_cast<std::size_t>(n));
      } else if (n == 0 || errno != EINTR) {
        open = false;
      }
    }

    bool next(json& out) {
      for (auto end = buffer.find('\n'); end != std::string::npos; end = buffer.find('\n')) {
        const auto line = buffer.substr(0, end);
        buffer.erase(0, end + 1);
        out = json::parse(line, nullptr, false);
        if (out.is_object()) {
          return true;
        }
      }
      return false;
    }
  };

  void run(WaylandConnection& connection, RenderContext& render, TextInputService& textInput,
           AsyncTextureCache& images, const std::string& appId) {
    auto* display = connection.display();
    auto& clipboard = connection.extension<pollen::Clipboard>();
    Theme theme;
    theme.reload();
    Commands commands;
    std::unique_ptr<Window> window;

    // The first render command gives the window its title and size.
    json command;
    while (!commands.next(command)) {
      commands.read();
      if (!commands.open) {
        return;
      }
    }
    window = std::make_unique<Window>(connection, render, textInput, appId, command);
    auto refresh = paletteChanged().connect([&window] { window->restyle(); });

    while (window->running()) {
      while (commands.next(command)) {
        if (command.value("type", "") == "quit") {
          return;
        }
        window->update(command);
      }
      theme.reload();
      if (wl_display_dispatch_pending(display) < 0) {
        throw std::runtime_error("Wayland dispatch failed");
      }
      DeferredCall::drainWakeFd();
      for (auto& task : DeferredCall::takePending()) {
        task();
      }
      TimerManager::instance().tick();
      connection.repeatTick();
      Surface::drainPendingFrameWork();
      Surface::drainPendingRenders();
      if (!window->running()) {
        break;
      }
      if (wl_display_prepare_read(display) != 0) {
        continue;
      }
      std::vector<pollfd> fds{{wl_display_get_fd(display), POLLIN, 0},
                              {DeferredCall::wakeFd(), POLLIN, 0},
                              {commands.open ? STDIN_FILENO : -1, POLLIN, 0}};
      const auto clipboardFds = clipboard.addPollFds(fds);
      const auto imageFds = images.addPollFds(fds);
      if (wl_display_flush(display) < 0) {
        if (errno != EAGAIN) {
          wl_display_cancel_read(display);
          throw std::runtime_error("Wayland flush failed");
        }
        fds[0].events |= POLLOUT;
      }
      // 2 s ceiling: picks up a new Noctalia palette.
      int timeout = Surface::hasPendingFrameWork() || Surface::hasPendingRenders() ? 0 : 2000;
      for (const int t : {TimerManager::instance().pollTimeoutMs(), connection.repeatPollTimeoutMs(),
                          clipboard.pollTimeoutMs()}) {
        if (t >= 0 && t < timeout) {
          timeout = t;
        }
      }
      if (poll(fds.data(), fds.size(), timeout) < 0) {
        const int error = errno;
        wl_display_cancel_read(display);
        if (error == EINTR) {
          continue;
        }
        throw std::runtime_error("event polling failed");
      }
      if (fds[0].revents & POLLIN) {
        if (wl_display_read_events(display) < 0) {
          throw std::runtime_error("Wayland connection lost");
        }
      } else {
        wl_display_cancel_read(display);
      }
      if (fds[0].revents & (POLLERR | POLLHUP | POLLNVAL)) {
        throw std::runtime_error("Wayland connection closed");
      }
      clipboard.dispatch(fds, clipboardFds);
      images.dispatch(fds, imageFds);
      if (fds[2].revents & (POLLIN | POLLHUP)) {
        commands.read();
        if (!commands.open) {
          return; // the Python side exited
        }
      }
    }
    emit({{"type", "closed"}});
  }
} // namespace

int main(int argc, char** argv) {
  try {
    const std::string appId = argc > 1 ? argv[1] : "io.roudix.app";
    setApplicationIdentity({.name = "roudix-ui", .envPrefix = "ROUDIX_UI"});
    std::signal(SIGPIPE, SIG_IGN);
    Input::setValidateKeyMatcher([](auto key, auto mods) { return !mods && KeySymbol::isEnter(key); });
    KeybindMatcher::setMatcher(KeybindAction::Validate, [](auto key, auto mods) {
      return !mods && KeySymbol::isEnterOrSpace(key);
    });
    KeybindMatcher::setMatcher(KeybindAction::Left, [](auto key, auto mods) { return !mods && KeySymbol::isLeft(key); });
    KeybindMatcher::setMatcher(KeybindAction::Right,
                               [](auto key, auto mods) { return !mods && KeySymbol::isRight(key); });
    WaylandConnection connection;
    if (!connection.connect()) {
      throw std::runtime_error("cannot connect to a Wayland compositor");
    }
    GlSharedContext shared;
    shared.initialize(connection.display());
    RenderContext render;
    render.initialize(shared);
    // Declared before the window (in run), so it outlives the images that use it.
    AsyncTextureCache images;
    images.initialize(&shared);
    render.setAsyncTextureCache(&images);
    if (!shared.hasSharedContext()) {
      images.setMakeCurrentCallback([&render] { render.backend().makeCurrentNoSurface(); });
    }
    TextInputService textInput;
    connection.setTextInputService(&textInput);
    Input::setTextClipboard(&connection.extension<pollen::Clipboard>());
    run(connection, render, textInput, images, appId);
    Input::setTextClipboard(nullptr);
    connection.setTextInputService(nullptr);
  } catch (const std::exception& e) {
    std::cerr << "roudix-ui-host: " << e.what() << '\n';
    return 1;
  }
}
