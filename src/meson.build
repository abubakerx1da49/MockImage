pkgdatadir = get_option('prefix') / get_option('datadir') / meson.project_name()
moduledir = pkgdatadir / 'mockimage'
gnome = import('gnome')

gnome.compile_resources('mockimage',
  'mockimage.gresource.xml',
  gresource_bundle: true,
  install: true,
  install_dir: pkgdatadir,
)

python = import('python')

conf = configuration_data()
conf.set('PYTHON', python.find_installation('python3').full_path())
conf.set('VERSION', meson.project_version())
conf.set('localedir', get_option('prefix') / get_option('localedir'))
conf.set('pkgdatadir', pkgdatadir)

configure_file(
  input: 'mockimage.in',
  output: 'mockimage',
  configuration: conf,
  install: true,
  install_dir: get_option('bindir'),
  install_mode: 'rwxr-xr-x'
)

mockimage_sources = [
  '__init__.py',
  'main.py',
  'window.py',
  'convert_page.py',
  'resize_page.py',
  'crop_page.py',
]

install_data(mockimage_sources, install_dir: moduledir)
