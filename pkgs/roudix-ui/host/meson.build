# Added to pollen's Meson project by ../default.nix, next to the toolkit.
executable('roudix-ui-host',
  'main.cpp', meson.project_source_root() / 'toolkit/ui/toml_palette.cpp',
  dependencies: [toolkit_dep, dependency('tomlplusplus', version: '>=3.4', include_type: 'system')],
  cpp_args: pollen_cpp_args,
  install: true,
  install_rpath: toolkit_install_dir,
  install_tag: 'roudix-ui',
)
