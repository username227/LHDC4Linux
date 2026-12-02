# SPDX-License-Identifier: GPL-3.0-or-later
# Tests and staged installation; never replace the distro's native codecs.
project('LHDC4Linux-tests', 'c', version: '0.1.0',
  meson_version: '>=0.60.0', default_options: ['c_std=gnu11', 'warning_level=2'])

fs = import('fs')
py = import('python').find_installation('python3')
cc = meson.get_compiler('c')
root = meson.project_source_root()
stock = get_option('stock_source')
plugin = get_option('lhdc_plugin')
encoder = get_option('encoder_library')
native = get_option('native_codec_dir')
if not fs.is_absolute(stock)
  stock = root / stock
endif
if not fs.is_absolute(plugin)
  plugin = root / plugin
endif
if not fs.is_absolute(encoder)
  encoder = root / encoder
endif
if not fs.is_absolute(native)
  native = root / native
endif
foreach required : [stock / 'spa/plugins/bluez5/media-codecs.h',
                    stock / 'spa/plugins/bluez5/lhdc4linux-abr.h',
                    plugin, encoder,
                    native / 'libspa-codec-bluez5-ldac.so',
                    native / 'libspa-codec-bluez5-sbc.so']
  if not fs.is_file(required)
    error('Required test input not found: ' + required)
  endif
endforeach

bluez = stock / 'spa/plugins/bluez5'
# PipeWire 1.6 compiles its private SPA structs with 128 channel slots,
# even though public raw.h defaults to 64. Match the actual plugin build
# or validate_config can write beyond the test's spa_audio_info object.
codec_abi_args = []
if fs.read(stock / 'meson.build').contains('-DSPA_AUDIO_MAX_CHANNELS=128u')
  codec_abi_args += ['-DSPA_AUDIO_MAX_CHANNELS=128u']
endif
binary = executable('check-binary-codecs', 'tests/check_binary_codecs.c',
  c_args: ['-I' + (stock / 'spa/include'), '-I' + bluez, '-Wno-unused-parameter'] + codec_abi_args,
  dependencies: cc.find_library('dl'))
abr = executable('check-abr', 'tests/check_abr.c',
  c_args: ['-I' + bluez, '-UNDEBUG', '-Werror'])
test('encoder-configurations', py,
  args: [files('tests/check_encoder.py'), encoder], suite: 'encoder', timeout: 180)
test('adaptive-state-machine', abr, suite: 'unit', timeout: 30)
test('controller', py,
  args: [files('tests/check_controller.py')], suite: 'unit', timeout: 30)
test('binary-codec-integration', py,
  args: [files('tests/run_binary_codecs.py'), binary, plugin, native],
  suite: 'integration', timeout: 240)

# Resolve the backend only for features that require it.
if get_option('virtual_bluetooth') or get_option('install_overlay')
  backend = get_option('bluez_backend')
  if not fs.is_absolute(backend)
    backend = root / backend
  endif
  if not fs.is_file(backend)
    error('Required patched backend not found: ' + backend)
  endif
endif

# Opt in until the fixture is validated on each supported distribution.
if get_option('virtual_bluetooth')
  test('virtual-bluetooth-integration', py,
    args: [files('tests/check_virtual_bluetooth.py'),
           '--backend', backend, '--plugin', plugin, '--encoder', encoder,
           '--native', native],
    suite: 'virtual-bluetooth', timeout: 240, is_parallel: false)
endif

# Explicitly opt in for packaging, not for ordinary development test builds.
if get_option('install_overlay')
  patchelf = find_program('patchelf')
  prefix = get_option('prefix')
  private_spa = prefix / get_option('libdir') / 'spa-0.2-lhdc4linux'
  native_spa = fs.parent(native)
  if private_spa == native_spa
    error('Private SPA directory must not be the native SPA directory')
  endif
  # Copy and relocate the three libraries in the build directory. Never
  # mutate the source artifacts or the distribution's installed libraries.
  custom_target('package-overlay-libraries',
    input: [backend, plugin, encoder],
    output: ['libspa-bluez5.so', 'libspa-codec-bluez5-lhdc.so',
             'liblhdc4linux-encoder.so'],
    command: [py, files('scripts/prepare-install-libs.py'), patchelf,
              '@INPUT0@', '@INPUT1@', '@INPUT2@',
              '@OUTPUT0@', '@OUTPUT1@', '@OUTPUT2@'],
    build_by_default: true, install: true,
    install_dir: [private_spa / 'bluez5', private_spa / 'bluez5', private_spa],
    install_mode: 'rwxr-xr-x')

  install_data('scripts/lhdc4linux', install_dir: get_option('bindir'),
               install_mode: 'rwxr-xr-x')
  install_data('data/lhdc4linux.desktop',
               install_dir: get_option('datadir') / 'applications')
  install_data('data/lhdc4linux-autostart.desktop',
               rename: 'lhdc4linux.desktop',
               install_dir: get_option('sysconfdir') / 'xdg/autostart')
  conf = configuration_data()
  conf.set('PRIVATE_SPA_DIR', private_spa)
  conf.set('NATIVE_SPA_DIR', native_spa)
  configure_file(input: 'data/wireplumber-lhdc4linux.conf.in',
    output: '50-lhdc4linux.conf', configuration: conf,
    install_dir: get_option('systemd_user_unit_dir') / 'wireplumber.service.d')
  licenses = get_option('datadir') / 'licenses/lhdc4linux'
  install_data('LICENSE', rename: 'GPL-3.0', install_dir: licenses)
  install_data(stock / 'COPYING', rename: 'PipeWire-MIT', install_dir: licenses)
  install_data('data/licenses/Apache-2.0.txt', 'data/licenses/NOTICE',
               install_dir: licenses)
  encoder_licenses = get_option('encoder_license_dir')
  if not fs.is_absolute(encoder_licenses)
    encoder_licenses = root / encoder_licenses
  endif
  if not fs.is_file(encoder_licenses / 'inventory.json')
    error('Missing encoder license inventory: ' + encoder_licenses)
  endif
  install_subdir(encoder_licenses, install_dir: licenses)
  install_data('README.md', 'docs/controller.md', 'docs/adaptive.md',
               'docs/distribution-testing.md', 'docs/installation.md',
               install_dir: get_option('datadir') / 'doc/lhdc4linux')
endif
