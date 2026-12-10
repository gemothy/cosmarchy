-- Minimal Hyprland config for the SDDM Wayland greeter.
-- SDDM starts the greeter itself after the compositor is ready.
hl.monitor({ output = "DSI-1", mode = "1080x2160", position = "0x0", scale = 2.5, transform = 1 })

hl.config({
  input = {
    kb_model = "planetcosmo",
    kb_layout = "jp",
    kb_variant = "",
  },
  misc = {
    disable_hyprland_logo = true,
    disable_splash_rendering = true,
    force_default_wallpaper = 0,
  },

  animations = {
    enabled = false,
  },
})
