-- Cosmo keyboard: English layer of the Japanese Cosmo (planetcosmo model).
-- Needs config/xkb/* installed.
hl.config({
  input = {
    kb_model = "planetcosmo",
    kb_layout = "jp",
    kb_variant = "",
    kb_options = "",
    repeat_rate = 40,
    repeat_delay = 250,
  },
})

-- Touchscreen (nt36672a-ts) follows the rotated panel. Not tap-tested yet.
hl.device({
  name = "nt36672a-ts",
  output = "DSI-1",
  transform = 1,
})
