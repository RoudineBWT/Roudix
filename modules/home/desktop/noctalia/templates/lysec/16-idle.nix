# Ly-sec's Noctalia config, adapted for Roudix (credits: see THIRD_PARTY.md).
# Idle behaviors (all disabled by default).
{
  idle = {
    behavior_order = [ "lock" "screen-off" "lock-and-suspend" ];
    behavior = {
      lock = {
        action = "lock";
        enabled = false;
        timeout = 5.0;
      };
      lock-and-suspend = {
        action = "lock_and_suspend";
        enabled = false;
        timeout = 5.0;
      };
      screen-off = {
        action = "screen_off";
        enabled = false;
        timeout = 10.0;
      };
    };
  };
}
