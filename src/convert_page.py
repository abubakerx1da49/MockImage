import os
import datetime
import threading
import subprocess
from gi.repository import Gtk, GLib, Pango

@Gtk.Template(resource_path='/x1da49/com/MockImage/convert-page.ui')
class MockimageConvertPage(Gtk.Box):
    __gtype_name__ = 'MockimageConvertPage'

    convert_state_stack = Gtk.Template.Child()
    convert_empty_page = Gtk.Template.Child()
    convert_select_btn_empty = Gtk.Template.Child()
    convert_list_box = Gtk.Template.Child()
    convert_add_btn = Gtk.Template.Child()
    convert_clear_btn = Gtk.Template.Child()
    convert_format_row = Gtk.Template.Child()
    convert_quality_row = Gtk.Template.Child()
    convert_quality_scale = Gtk.Template.Child()
    convert_quality_val_lbl = Gtk.Template.Child()
    convert_dest_row = Gtk.Template.Child()
    convert_dest_btn = Gtk.Template.Child()
    convert_progress = Gtk.Template.Child()
    convert_status_lbl = Gtk.Template.Child()
    convert_start_btn = Gtk.Template.Child()

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.window = None
        self.dest_dir = None
        self.dest_manually_selected = False
        self.row_labels = {}
        self.active_formats = []
        self.saved_format = None

    def setup(self, window):
        self.window = window
        
        # Connect signals
        self.convert_select_btn_empty.connect("clicked", lambda *_: self.window.choose_images())
        self.convert_add_btn.connect("clicked", lambda *_: self.window.choose_images())
        self.convert_clear_btn.connect("clicked", lambda *_: self.window.clear_all_paths())
        
        self.convert_format_row.connect("notify::selected", self.on_format_changed)
        self.convert_quality_scale.connect("value-changed", self.on_quality_changed)
        self.convert_dest_btn.connect("clicked", lambda *_: self.window.choose_folder(self.on_dest_selected))
        self.convert_start_btn.connect("clicked", lambda *_: self.start_conversion())

        # Load loaded format (if any)
        if self.window.saved_convert_format:
            self.saved_format = self.window.saved_convert_format

        # Initial quality label sync
        val = int(self.convert_quality_scale.get_value())
        self.convert_quality_val_lbl.set_label(f"{val}%")

    def on_dest_selected(self, folder):
        self.dest_dir = folder
        self.dest_manually_selected = True
        self.convert_dest_row.set_subtitle(folder)
        self.window.save_settings()

    def on_format_changed(self, combo_row, spec):
        selected = combo_row.get_selected()
        if selected < 0 or selected >= len(self.active_formats):
            return
        target_ext = self.active_formats[selected][1]
        show_quality = target_ext.lower() in [".jpg", ".jpeg", ".webp", ".avif", ".tiff"]
        self.convert_quality_row.set_visible(show_quality)
        self.window.save_settings()

    def on_quality_changed(self, scale):
        val = int(scale.get_value())
        self.convert_quality_val_lbl.set_label(f"{val}%")
        self.window.save_settings()

    def update_format_dropdown(self):
        formats_list = [
            ("PNG", ".png"),
            ("JPEG", ".jpg"),
            ("WEBP", ".webp"),
            ("AVIF", ".avif"),
            ("BMP", ".bmp"),
            ("TIFF", ".tiff"),
            ("GIF", ".gif"),
            ("ICO", ".ico"),
            ("SVG", ".svg")
        ]
        
        single_ext = None
        if self.window.image_paths:
            exts = {os.path.splitext(p)[1].lower() for p in self.window.image_paths}
            if len(exts) == 1:
                single_ext = list(exts)[0]
                if single_ext == ".jpeg":
                    single_ext = ".jpg"
                    
        self.active_formats = []
        display_names = []
        for name, ext in formats_list:
            if single_ext and ext == single_ext:
                continue
            self.active_formats.append((name, ext))
            display_names.append(name)
            
        self.convert_format_row.set_model(Gtk.StringList.new(display_names))
        
        if self.saved_format and self.saved_format in display_names:
            idx = display_names.index(self.saved_format)
            self.convert_format_row.set_selected(idx)
        elif display_names:
            self.convert_format_row.set_selected(0)

    def update_ui_state(self, common_dir):
        # Clear list box
        while True:
            row = self.convert_list_box.get_row_at_index(0)
            if not row:
                break
            self.convert_list_box.remove(row)
            
        self.row_labels.clear()
        self.update_format_dropdown()
        
        if not self.dest_manually_selected:
            self.dest_dir = common_dir
            
        if self.dest_dir:
            self.convert_dest_row.set_subtitle(self.dest_dir)
        else:
            self.convert_dest_row.set_subtitle("No folder selected")
            
        if not self.window.image_paths:
            self.convert_state_stack.set_visible_child_name("empty")
        else:
            self.convert_state_stack.set_visible_child_name("loaded")
            for path in self.window.image_paths:
                row = self.create_image_row(path)
                self.convert_list_box.append(row)

    def create_image_row(self, file_path):
        row = Gtk.ListBoxRow()
        
        box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
        box.set_margin_start(12)
        box.set_margin_end(12)
        box.set_margin_top(8)
        box.set_margin_bottom(8)
        
        icon = Gtk.Image.new_from_icon_name("image-x-generic-symbolic")
        box.append(icon)
        
        vbox = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        vbox.set_hexpand(True)
        
        filename = os.path.basename(file_path)
        dirname = os.path.dirname(file_path)
        
        try:
            orig_size = os.path.getsize(file_path)
            size_str = self.window.format_size(orig_size)
        except Exception:
            size_str = "Unknown size"
            
        name_label = Gtk.Label(label=filename)
        name_label.set_halign(Gtk.Align.START)
        name_label.set_ellipsize(Pango.EllipsizeMode.END)
        name_label.add_css_class("heading")
        
        path_label = Gtk.Label(label=f"{size_str} | {dirname}")
        path_label.set_halign(Gtk.Align.START)
        path_label.set_ellipsize(Pango.EllipsizeMode.END)
        path_label.add_css_class("caption")
        path_label.add_css_class("dim-label")
        
        vbox.append(name_label)
        vbox.append(path_label)
        box.append(vbox)
        
        remove_btn = Gtk.Button.new_from_icon_name("window-close-symbolic")
        remove_btn.add_css_class("flat")
        remove_btn.connect("clicked", lambda *_: self.window.remove_image_path(row, file_path))
        box.append(remove_btn)
        
        row.set_child(box)
        self.row_labels[file_path] = path_label
        return row

    def start_conversion(self):
        if not self.window.image_paths or not self.window.imagemagick_cmd:
            return
            
        if not self.dest_dir:
            return
            
        self.convert_start_btn.set_sensitive(False)
        self.convert_progress.set_fraction(0.0)
        self.convert_progress.set_visible(True)
        self.convert_status_lbl.set_label("Starting conversion…")
        self.convert_status_lbl.set_visible(True)
        self.convert_status_lbl.remove_css_class("error")
        self.convert_status_lbl.remove_css_class("success")
        
        thread = threading.Thread(target=self.conversion_worker)
        thread.daemon = True
        thread.start()

    def conversion_worker(self):
        timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
        folder_name = f"convert-{timestamp}"
        export_dir = os.path.join(self.dest_dir, folder_name)
        
        try:
            os.makedirs(export_dir, exist_ok=True)
        except Exception as e:
            GLib.idle_add(self.on_conversion_finished, False, None, f"Failed to create directory: {e}")
            return
            
        format_idx = self.convert_format_row.get_selected()
        target_name, target_ext = self.active_formats[format_idx]
        quality = int(self.convert_quality_scale.get_value())
        show_quality = self.convert_quality_row.get_visible()
        
        total = len(self.window.image_paths)
        successful = 0
        
        for i, src_path in enumerate(self.window.image_paths):
            GLib.idle_add(self.convert_progress.set_fraction, i / total)
            GLib.idle_add(self.convert_status_lbl.set_label, f"Converting image {i+1} of {total}…")
            
            filename = os.path.basename(src_path)
            dest_path = self.window.get_export_path(export_dir, filename, target_ext)
            
            host_src = self.window.resolve_host_path(src_path)
            host_dest = self.window.resolve_host_path(dest_path)
            
            args = list(self.window.imagemagick_cmd) + [host_src]
            if show_quality:
                args += ["-quality", str(quality)]
            args.append(host_dest)
            
            try:
                res = subprocess.run(args, capture_output=True, text=True)
                if res.returncode == 0:
                    successful += 1
                    try:
                        src_size = os.path.getsize(src_path)
                        dest_size = os.path.getsize(dest_path)
                        src_str = self.window.format_size(src_size)
                        dest_str = self.window.format_size(dest_size)
                        diff_pct = ((dest_size - src_size) / src_size) * 100
                        comparison_str = f"Original: {src_str} → Exported: {dest_str} ({diff_pct:+.1f}%)"
                        GLib.idle_add(self.update_row_label, src_path, comparison_str)
                    except Exception:
                        pass
            except Exception:
                pass
                
        GLib.idle_add(self.on_conversion_finished, successful == total, export_dir, f"Successfully processed {successful} of {total} images.")

    def update_row_label(self, path, comparison_str):
        if path in self.row_labels:
            self.row_labels[path].set_label(comparison_str)

    def on_conversion_finished(self, success, export_dir, message):
        self.convert_progress.set_visible(False)
        self.convert_start_btn.set_sensitive(True)
        
        if success:
            friendly_path = export_dir
            home = os.path.expanduser("~")
            if export_dir.startswith(home):
                friendly_path = export_dir.replace(home, "~")
            self.convert_status_lbl.set_label(f"Success! Exported to {friendly_path}")
            self.convert_status_lbl.add_css_class("success")
        else:
            self.convert_status_lbl.set_label(message or "Some conversions failed.")
            self.convert_status_lbl.add_css_class("error")
