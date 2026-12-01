# SPDX-License-Identifier: GPL-3.0-or-later
# Standalone test harness; never rebuild or replace the distro's native codecs.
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
binary = executable('check-binary-codecs', 'tests/check_binary_codecs.c',
  c_args: ['-I' + (stock / 'spa/include'), '-I' + bluez, '-Wno-unused-parameter'],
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
