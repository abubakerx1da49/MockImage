# window.py
#
# Copyright 2026 Hobbies
#
# This program is free software: you can redistribute it and/or modify
# it under the terms of the GNU General Public License as published by
# the Free Software Foundation, either version 3 of the License, or
# (at your option) any later version.
#
# This program is distributed in the hope that it will be useful,
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
# GNU General Public License for more details.
#
# You should have received a copy of the GNU General Public License
# along with this program.  If not, see <https://www.gnu.org/licenses/>.
#
# SPDX-License-Identifier: GPL-3.0-or-later

import os
import json
import shutil
import subprocess
from gi.repository import Adw, Gtk, Gio, Gdk, GLib

from .convert_page import MockimageConvertPage
from .resize_page import MockimageResizePage
from .crop_page import MockimageCropPage

@Gtk.Template(resource_path='/x1da49/com/MockImage/window.ui')
class MockimageWindow(Adw.ApplicationWindow):
    __gtype_name__ = 'MockimageWindow'

    # Template children
    switcher_title = Gtk.Template.Child()
    view_stack = Gtk.Template.Child()
    convert_page = Gtk.Template.Child()
    resize_page = Gtk.Template.Child()
    crop_page = Gtk.Template.Child()

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        
        self.image_paths = []
        self.saved_convert_format = None
        
        # Check ImageMagick
        self.imagemagick_cmd, self.imagemagick_version = self.check_imagemagick()
        
        # Initialize sub-pages
        self.convert_page.setup(self)
        self.resize_page.setup(self)
        self.crop_page.setup(self)
        
        # Load persistent settings
        self.load_settings()
        
        # Setup drag and drop
        drop_target = Gtk.DropTarget.new(Gdk.FileList, Gdk.DragAction.COPY)
        drop_target.connect("drop", self.on_file_drop)
        self.add_controller(drop_target)
        
        # Disable buttons if ImageMagick not found
        if not self.imagemagick_cmd:
            msg = "Error: ImageMagick not found. Please install ImageMagick."
            self.convert_page.convert_status_lbl.set_label(msg)
            self.convert_page.convert_status_lbl.set_visible(True)
            self.convert_page.convert_status_lbl.add_css_class("error")
            self.convert_page.convert_start_btn.set_sensitive(False)
            
            self.resize_page.resize_status_lbl.set_label(msg)
            self.resize_page.resize_status_lbl.set_visible(True)
            self.resize_page.resize_status_lbl.add_css_class("error")
            self.resize_page.resize_start_btn.set_sensitive(False)
            
            self.crop_page.crop_status_lbl.set_label(msg)
            self.crop_page.crop_status_lbl.set_visible(True)
            self.crop_page.crop_status_lbl.add_css_class("error")
            self.crop_page.crop_start_btn.set_sensitive(False)
            
        # Initial UI setup
        self.update_ui_state()

    def check_imagemagick(self):
        """Check for ImageMagick installation and get the version/command."""
        def test_cmd(cmd_list):
            try:
                res = subprocess.run(cmd_list + ["--version"], capture_output=True, text=True, timeout=2)
                if res.returncode == 0:
                    return res.stdout.splitlines()[0]
            except Exception:
                pass
            return None

        # 1. Try local magick
        if shutil.which("magick") is not None:
            ver = test_cmd(["magick"])
            if ver:
                return ["magick"], ver

        # 2. Try local convert
        if shutil.which("convert") is not None:
            ver = test_cmd(["convert"])
            if ver:
                return ["convert"], ver

        # 3. Try flatpak-spawn for host commands
        if shutil.which("flatpak-spawn") is not None:
            ver = test_cmd(["flatpak-spawn", "--host", "magick"])
            if ver:
                return ["flatpak-spawn", "--host", "magick"], ver
            
            ver = test_cmd(["flatpak-spawn", "--host", "convert"])
            if ver:
                return ["flatpak-spawn", "--host", "convert"], ver

        # 4. Fallback: try raw execution directly
        ver = test_cmd(["magick"])
        if ver:
            return ["magick"], ver
            
        ver = test_cmd(["convert"])
        if ver:
            return ["convert"], ver

        return None, None

    def get_settings_file_path(self):
        """Get the absolute filepath of the application settings file."""
        config_dir = os.path.join(GLib.get_user_config_dir(), "mockimage")
        os.makedirs(config_dir, exist_ok=True)
        return os.path.join(config_dir, "settings.json")

    def save_settings(self):
        """Persist current UI customization settings to JSON."""
        convert_format = None
        try:
            format_idx = self.convert_page.convert_format_row.get_selected()
            if 0 <= format_idx < len(self.convert_page.active_formats):
                convert_format = self.convert_page.active_formats[format_idx][0]
        except Exception:
            pass

        settings = {
            "convert_format": convert_format,
            "convert_quality": int(self.convert_page.convert_quality_scale.get_value()),
            "convert_dest_dir": self.convert_page.dest_dir if self.convert_page.dest_manually_selected else None,
            "convert_dest_manually_selected": self.convert_page.dest_manually_selected,
            
            "resize_mode": self.resize_page.resize_mode_row.get_selected(),
            "resize_width": int(self.resize_page.resize_width_spin.get_value()),
            "resize_height": int(self.resize_page.resize_height_spin.get_value()),
            "resize_aspect": self.resize_page.resize_aspect_switch.get_active(),
            "resize_scale": int(self.resize_page.resize_scale_spin.get_value()),
            "resize_size": int(self.resize_page.resize_size_spin.get_value()),
            "resize_size_unit": self.resize_page.resize_size_unit.get_active(),
            "resize_quality": int(self.resize_page.resize_quality_scale.get_value()),
            "resize_dest_dir": self.resize_page.dest_dir if self.resize_page.dest_manually_selected else None,
            "resize_dest_manually_selected": self.resize_page.dest_manually_selected,
            
            "crop_dest_dir": self.crop_page.dest_dir if self.crop_page.dest_manually_selected else None,
            "crop_dest_manually_selected": self.crop_page.dest_manually_selected,
            "crop_aspect": self.crop_page.crop_aspect_row.get_selected()
        }
        
        try:
            with open(self.get_settings_file_path(), "w") as f:
                json.dump(settings, f, indent=4)
        except Exception:
            pass

    def load_settings(self):
        """Load persistent customization settings from JSON."""
        path = self.get_settings_file_path()
        if not os.path.exists(path):
            return
            
        try:
            with open(path, "r") as f:
                settings = json.load(f)
                
            # Convert tab settings
            if "convert_quality" in settings:
                self.convert_page.convert_quality_scale.set_value(settings["convert_quality"])
            if "convert_dest_manually_selected" in settings:
                self.convert_page.dest_manually_selected = settings["convert_dest_manually_selected"]
            if "convert_dest_dir" in settings and settings["convert_dest_dir"]:
                self.convert_page.dest_dir = settings["convert_dest_dir"]
                
            # Resize tab settings
            if "resize_mode" in settings:
                self.resize_page.resize_mode_row.set_selected(settings["resize_mode"])
            if "resize_width" in settings:
                self.resize_page.resize_width_spin.set_value(settings["resize_width"])
            if "resize_height" in settings:
                self.resize_page.resize_height_spin.set_value(settings["resize_height"])
            if "resize_aspect" in settings:
                self.resize_page.resize_aspect_switch.set_active(settings["resize_aspect"])
            if "resize_scale" in settings:
                self.resize_page.resize_scale_spin.set_value(settings["resize_scale"])
            if "resize_size" in settings:
                self.resize_page.resize_size_spin.set_value(settings["resize_size"])
            if "resize_size_unit" in settings:
                self.resize_size_unit.set_active(settings["resize_size_unit"])
            if "resize_quality" in settings:
                self.resize_page.resize_quality_scale.set_value(settings["resize_quality"])
            if "resize_dest_manually_selected" in settings:
                self.resize_page.dest_manually_selected = settings["resize_dest_manually_selected"]
            if "resize_dest_dir" in settings and settings["resize_dest_dir"]:
                self.resize_page.dest_dir = settings["resize_dest_dir"]
                
            # Crop tab settings
            if "crop_dest_manually_selected" in settings:
                self.crop_page.dest_manually_selected = settings["crop_dest_manually_selected"]
            if "crop_dest_dir" in settings and settings["crop_dest_dir"]:
                self.crop_page.dest_dir = settings["crop_dest_dir"]
            if "crop_aspect" in settings:
                self.crop_page.crop_aspect_row.set_selected(settings["crop_aspect"])
                
            self.saved_convert_format = settings.get("convert_format")
        except Exception:
            pass

    def resolve_host_path(self, path):
        """Resolve sandboxed document portal paths (/run/user/.../doc/) to real host paths."""
        if not path:
            return path
            
        # 1. Try GLib xattr (available in modern flatpak/xdg-desktop-portal setups)
        try:
            f = Gio.File.new_for_path(path)
            info = f.query_info("xattr::user.document-portal.host-path", Gio.FileQueryInfoFlags.NONE, None)
            real_path = info.get_attribute_string("xattr::user.document-portal.host-path")
            if real_path and os.path.exists(real_path):
                return real_path
        except Exception:
            pass

        # 2. Query document portal via sandboxed/host D-Bus APIs
        parts = path.split('/')
        if 'doc' in parts:
            idx = parts.index('doc')
            if idx + 1 < len(parts):
                doc_id = parts[idx + 1]
                if doc_id == 'by-app' and idx + 3 < len(parts):
                    doc_id = parts[idx + 3]
                
                # A. Try sandboxed DBus GetHostPaths (portal v5+)
                try:
                    bus = Gio.bus_get_sync(Gio.BusType.SESSION, None)
                    proxy = Gio.DBusProxy.new_sync(
                        bus,
                        Gio.DBusProxyFlags.NONE,
                        None,
                        "org.freedesktop.portal.Documents",
                        "/org/freedesktop/portal/documents",
                        "org.freedesktop.portal.Documents",
                        None
                    )
                    res = proxy.call_sync(
                        "GetHostPaths",
                        GLib.Variant("(as)", ([doc_id],)),
                        Gio.DBusCallFlags.NONE,
                        -1,
                        None
                    )
                    paths, _ = res.unpack()
                    if paths and paths[0]:
                        host_path = paths[0]
                        filename = os.path.basename(path)
                        if filename and os.path.isdir(host_path):
                            test_path = os.path.join(host_path, filename)
                            if os.path.exists(test_path):
                                return test_path
                        return host_path
                except Exception:
                    pass

                # B. Try host-side DBus Info(doc_id) fallback via flatpak-spawn
                if shutil.which("flatpak-spawn") is not None:
                    try:
                        cmd = [
                            "flatpak-spawn", "--host", "gdbus", "call",
                            "--session",
                            "--dest", "org.freedesktop.portal.Documents",
                            "--object-path", "/org/freedesktop/portal/documents",
                            "--method", "org.freedesktop.portal.Documents.Info",
                            doc_id
                        ]
                        res = subprocess.run(cmd, capture_output=True, text=True, timeout=2)
                        if res.returncode == 0:
                            out = res.stdout.strip()
                            parsed_path = None
                            if "b'" in out:
                                start = out.find("b'") + 2
                                end = out.find("'", start)
                                parsed_path = out[start:end]
                            elif '[' in out:
                                start = out.find('[') + 1
                                end = out.find(']', start)
                                numbers = out[start:end].split(',')
                                try:
                                    bytes_arr = bytes([int(n.strip()) for n in numbers if n.strip()])
                                    parsed_path = bytes_arr.decode('utf-8')
                                except Exception:
                                    pass
                            
                            if parsed_path:
                                filename = os.path.basename(path)
                                if filename and os.path.isdir(parsed_path):
                                    test_path = os.path.join(parsed_path, filename)
                                    if os.path.exists(test_path):
                                        return test_path
                                return parsed_path
                    except Exception:
                        pass
                    
        return path

    def extract_file_path(self, gio_file):
        """Extract a valid local or portal file path from a Gio.File object."""
        if not gio_file:
            return None
        path = gio_file.get_path()
        if not path:
            try:
                uri = gio_file.get_uri()
                if uri and uri.startswith("file://"):
                    path = GLib.filename_from_uri(uri)[0]
                elif uri:
                    path = uri
            except Exception:
                pass
        return path

    def process_and_add_path(self, raw_path):
        if not raw_path:
            return
        real_path = self.resolve_host_path(raw_path)
        if real_path and os.path.exists(real_path) and os.access(real_path, os.R_OK):
            self.add_image_path(real_path)
        elif os.path.exists(raw_path) and os.access(raw_path, os.R_OK):
            self.add_image_path(raw_path)
        else:
            self.add_image_path(real_path or raw_path)

    def on_file_drop(self, target, value, x, y):
        """Handle dragged and dropped files."""
        if isinstance(value, Gdk.FileList):
            files = value.get_files()
            for file in files:
                path = self.extract_file_path(file)
                self.process_and_add_path(path)
            return True
        return False

    def choose_images(self):
        """Open a native file chooser dialog for multiple images."""
        chooser = Gtk.FileChooserNative.new(
            title="Select Images",
            parent=self,
            action=Gtk.FileChooserAction.OPEN,
            accept_label="_Open",
            cancel_label="_Cancel"
        )
        chooser.set_select_multiple(True)
        
        img_filter = Gtk.FileFilter.new()
        img_filter.set_name("All Images")
        img_filter.add_mime_type("image/png")
        img_filter.add_mime_type("image/jpeg")
        img_filter.add_mime_type("image/webp")
        img_filter.add_mime_type("image/heic")
        img_filter.add_mime_type("image/avif")
        img_filter.add_mime_type("image/gif")
        img_filter.add_mime_type("image/tiff")
        img_filter.add_mime_type("image/bmp")
        chooser.add_filter(img_filter)
        
        all_filter = Gtk.FileFilter.new()
        all_filter.set_name("All Files")
        all_filter.add_pattern("*")
        chooser.add_filter(all_filter)

        def on_response(dialog, response_id):
            if response_id == Gtk.ResponseType.ACCEPT:
                files_list = dialog.get_files()
                for i in range(files_list.get_n_items()):
                    file = files_list.get_item(i)
                    path = self.extract_file_path(file)
                    self.process_and_add_path(path)
            dialog.destroy()

        chooser.connect("response", on_response)
        chooser.show()

    def choose_folder(self, callback):
        """Open a native file chooser dialog for selecting a folder."""
        chooser = Gtk.FileChooserNative.new(
            title="Select Output Folder",
            parent=self,
            action=Gtk.FileChooserAction.SELECT_FOLDER,
            accept_label="_Select",
            cancel_label="_Cancel"
        )
        
        def on_response(dialog, response_id):
            if response_id == Gtk.ResponseType.ACCEPT:
                folder_file = dialog.get_file()
                folder = self.extract_file_path(folder_file)
                if folder:
                    real_folder = self.resolve_host_path(folder)
                    callback(real_folder or folder)
            dialog.destroy()
            
        chooser.connect("response", on_response)
        chooser.show()

    def add_image_path(self, path):
        if path and path not in self.image_paths:
            self.image_paths.append(path)
            self.update_ui_state()

    def remove_image_path(self, row, path):
        if path in self.image_paths:
            self.image_paths.remove(path)
            self.update_ui_state()

    def clear_all_paths(self):
        self.image_paths.clear()
        self.convert_page.dest_manually_selected = False
        self.resize_page.dest_manually_selected = False
        self.crop_page.dest_manually_selected = False
        self.convert_page.dest_dir = None
        self.resize_page.dest_dir = None
        self.crop_page.dest_dir = None
        self.crop_page.pixbuf = None
        self.crop_page.image_path = None
        self.save_settings()
        self.update_ui_state()

    def format_size(self, bytes_size):
        for unit in ['B', 'KB', 'MB', 'GB']:
            if bytes_size < 1024:
                return f"{bytes_size:.1f} {unit}"
            bytes_size /= 1024
        return f"{bytes_size:.1f} TB"

    def get_export_path(self, export_dir, filename, target_ext):
        base_name = os.path.splitext(filename)[0]
        out_name = f"{base_name}{target_ext}"
        out_path = os.path.join(export_dir, out_name)
        
        counter = 1
        while os.path.exists(out_path):
            out_name = f"{base_name}_{counter}{target_ext}"
            out_path = os.path.join(export_dir, out_name)
            counter += 1
            
        return out_path

    def update_ui_state(self):
        # Calculate auto output directory if not manually selected
        common_dir = None
        if self.image_paths:
            dirs = {os.path.dirname(p) for p in self.image_paths}
            if len(dirs) == 1:
                common_dir = list(dirs)[0]
            else:
                common_dir = os.path.dirname(self.image_paths[0])
            
            # If the path is a sandboxed portal path, fallback to local Pictures
            if "/run/user/" in common_dir or "/doc/" in common_dir or "/run/flatpak/" in common_dir:
                pictures_dir = GLib.get_user_special_dir(GLib.UserDirectory.DIRECTORY_PICTURES)
                if not pictures_dir:
                    pictures_dir = os.path.expanduser("~/Pictures")
                common_dir = os.path.join(pictures_dir, "MockImage")
        
        self.convert_page.update_ui_state(common_dir)
        self.resize_page.update_ui_state(common_dir)
        self.crop_page.update_ui_state(common_dir)
