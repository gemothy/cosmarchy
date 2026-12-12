# Contributing to Cosmarchy

Start with a focused issue or a pull request from a feature branch in your fork.
Include the problem, what changed and how you checked it. For hardware reports,
include the panel model, kernel release, desktop version and whether you used a
physical device, simulated input or a build check. An untested panel is a good
reason to ask for review. You do not need to flash a phone to contribute.

## Checks without a phone

From the repository root, run the tests relevant to your change.

```sh
python3 -B -m unittest discover -s services/device/tests
bash firmware/codi/test.sh
git diff --check
```

Use Python 3, Bash and a C compiler with address and undefined-behaviour
sanitizers. The cover tests use temporary frame buffers and simulated serial
links. For artwork changes, run `bash firmware/codi/atlas.sh` with FFmpeg and
include the updated Home sprites. See [In Orbit](firmware/codi/README.md).

## Hardware reports and privacy

- Read the [compatibility notes](README.md#hardware-compatibility) first.
  Distinguish SIM detection, signal, registration and actual service.
- Describe recovery prerequisites for changes to power, boot or the cover
  controller. Keep device-specific images and calibration on your own hardware.
- Share only the relevant redacted result. Exclude raw modem logs, IMEI, IMSI,
  ICCID, EID, activation codes, contact details, credentials, Wi-Fi names,
  calendar links, personal notes and backups. Use synthetic test fixtures.
- Check your staged diff and Git author email before pushing. Use a GitHub
  noreply address if you want to keep your email private.

## Sources and licenses

Keep upstream notices and SPDX headers. Cite the source revision and describe
local changes when importing code. The [MD1](firmware/md1/LICENSE),
[CCCI file service](firmware/md1/ccci-fsd/LICENSE) and
[STM32](firmware/codi/stm32/LICENSE) directories include license texts.
Check each component's terms. No repository-wide license has been selected.
Only submit material you have permission to share. Do not attach vendor
firmware or partition dumps.

## Release checks

Run `bash tools/check-release.sh` from the repository root for the source checks, mocked service tests, sanitizer runs and cover replay. This can also run inside an unpacked source archive. Use a checkout without build products. The tests do not register with a network, load a module, flash hardware or install profiles.

For a read-only comparison with a reference deployment, generate manifests on the host with `python3 -B tools/manifest.py desktop` and `python3 -B tools/manifest.py system`. Inspect the paths, then feed the files to `sha256sum -c -` on the phone. Run the desktop comparison from the desktop user's home. The system list uses absolute paths. Separately run `services/device/check-reference.sh` as root on the matching private reference phone only. Hashes of local recovery bundles are specific to that installation.

An optional `python3 -I -B services/device/tests/soak.py` run on the device samples service health every two minutes for two hours. It prints only aggregate counters. It does not wake the cover, hold a sleep inhibitor, open the modem or change wireless state. Keep the machine awake for a wall-clock run. Check for a full sequence of 61 samples, cover restarts, missing handshakes while lit, unclosed streams, suspend errors and memory trends. An idle test cannot qualify voice quality, RF performance or location accuracy.

For the plugged-in idle test, start with the lid open, the cover lit and the phone service off. Save standard output to a fresh JSONL file, then run `python3 -B tools/soak-report.py < samples.jsonl`. The report rejects missing or duplicate readings, timing drift over ten seconds, failed handshakes, audio left open, new restarts and changes to suspend counters. Available memory includes reclaimable cache. The test samples state every two minutes and can miss shorter interruptions.
