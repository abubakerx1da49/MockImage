import os
import datetime
import threading
import subprocess
from gi.repository import Gtk, GLib, Pango

@Gtk.Template(resource_path='/x1da49/com/MockImage/resize-page.ui')
class MockimageResizePage(Gtk.Box):
    __gtype_name__ = 'MockimageResizePage'

    resize_state_stack = Gtk.Template.Child()
    resize_empty_page = Gtk.Template.Child()
    resize_select_btn_empty = Gtk.Template.Child()
    resize_list_box = Gtk.Template.Child()
    resize_add_btn = Gtk.Template.Child()
    resize_clear_btn = Gtk.Template.Child()
    resize_mode_row = Gtk.Template.Child()
    resize_width_row = Gtk.Template.Child()
    resize_width_spin = Gtk.Template.Child()
    resize_height_row = Gtk.Template.Child()
    resize_height_spin = Gtk.Template.Child()
    resize_aspect_row = Gtk.Template.Child()
    resize_aspect_switch = Gtk.Template.Child()
    resize_scale_row = Gtk.Template.Child()
    resize_scale_spin = Gtk.Template.Child()
    resize_size_row = Gtk.Template.Child()
    resize_size_spin = Gtk.Template.Child()
    resize_size_unit = Gtk.Template.Child()
    resize_quality_row = Gtk.Template.Child()
    resize_quality_scale = Gtk.Template.Child()
    resize_quality_val_lbl = Gtk.Template.Child()
    resize_dest_row = Gtk.Template.Child()
    resize_dest_btn = Gtk.Template.Child()
    resize_progress = Gtk.Template.Child()
    resize_status_lbl = Gtk.Template.Child()
    resize_start_btn = Gtk.Template.Child()

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.window = None
        self.dest_dir = None
        self.dest_manually_selected = False
        self.row_labels = {}

    def setup(self, window):
        self.window = window
        
        # Populate combo row programmatically (to match GTK dynamic expectations safely)
        self.resize_mode_row.set_model(Gtk.StringList.new([
            "By Dimensions (Pixels)", "By Scale (Percentage)", "By Target File Size"
        ]))

        # Connect signals
        self.resize_select_btn_empty.connect("clicked", lambda *_: self.window.choose_images())
        self.resize_add_btn.connect("clicked", lambda *_: self.window.choose_images())
        self.resize_clear_btn.connect("clicked", lambda *_: self.window.clear_all_paths())
        
        self.resize_mode_row.connect("notify::selected", self.on_mode_changed)
        self.resize_quality_scale.connect("value-changed", self.on_quality_changed)
        self.resize_dest_btn.connect("clicked", lambda *_: self.window.choose_folder(self.on_dest_selected))
        self.resize_start_btn.connect("clicked", lambda *_: self.start_resizing())

        self.resize_width_spin.connect("value-changed", lambda *_: self.window.save_settings())
        self.resize_height_spin.connect("value-changed", lambda *_: self.window.save_settings())
        self.resize_aspect_switch.connect("notify::active", lambda *_: self.window.save_settings())
        self.resize_scale_spin.connect("value-changed", lambda *_: self.window.save_settings())
        self.resize_size_spin.connect("value-changed", lambda *_: self.window.save_settings())
        self.resize_size_unit.connect("changed", lambda *_: self.window.save_settings())

        # Load loaded settings (if any)
        val = int(self.resize_quality_scale.get_value())
        self.resize_quality_val_lbl.set_label(f"{val}%")

    def on_dest_selected(self, folder):
        self.dest_dir = folder
        self.dest_manually_selected = True
        self.resize_dest_row.set_subtitle(folder)
        self.window.save_settings()

    def on_quality_changed(self, scale):
        val = int(scale.get_value())
        self.resize_quality_val_lbl.set_label(f"{val}%")
        self.window.save_settings()

    def on_mode_changed(self, combo_row, spec):
        selected = combo_row.get_selected()
        self.resize_width_row.set_visible(selected == 0)
        self.resize_height_row.set_visible(selected == 0)
        self.resize_aspect_row.set_visible(selected == 0)
        
        self.resize_scale_row.set_visible(selected == 1)
        self.resize_size_row.set_visible(selected == 2)
        
        self.resize_quality_row.set_visible(selected != 2)
        self.window.save_settings()

    def update_ui_state(self, common_dir):
        # Clear list box
        while True:
            row = self.resize_list_box.get_row_at_index(0)
            if not row:
                break
            self.resize_list_box.remove(row)
            
        self.row_labels.clear()
        
        if not self.dest_manually_selected:
            self.dest_dir = common_dir
            
        if self.dest_dir:
            self.resize_dest_row.set_subtitle(self.dest_dir)
        else:
            self.resize_dest_row.set_subtitle("No folder selected")
            
        if not self.window.image_paths:
            self.resize_state_stack.set_visible_child_name("empty")
        else:
            self.resize_state_stack.set_visible_child_name("loaded")
            for path in self.window.image_paths:
                row = self.create_image_row(path)
                self.resize_list_box.append(row)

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

    def start_resizing(self):
        if not self.window.image_paths or not self.window.imagemagick_cmd:
            return
            
        if not self.dest_dir:
            return
            
        self.resize_start_btn.set_sensitive(False)
        self.resize_progress.set_fraction(0.0)
        self.resize_progress.set_visible(True)
        self.resize_status_lbl.set_label("Starting resizing…")
        self.resize_status_lbl.set_visible(True)
        self.resize_status_lbl.remove_css_class("error")
        self.resize_status_lbl.remove_css_class("success")
        
        thread = threading.Thread(target=self.resizing_worker)
        thread.daemon = True
        thread.start()

    def resizing_worker(self):
        timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
        folder_name = f"resize-{timestamp}"
        export_dir = os.path.join(self.dest_dir, folder_name)
        
        try:
            os.makedirs(export_dir, exist_ok=True)
        except Exception as e:
            GLib.idle_add(self.on_resizing_finished, False, None, f"Failed to create directory: {e}")
            return
            
        mode = self.resize_mode_row.get_selected()
        quality = int(self.resize_quality_scale.get_value())
        
        total = len(self.window.image_paths)
        successful = 0
        
        for i, src_path in enumerate(self.window.image_paths):
            GLib.idle_add(self.resize_progress.set_fraction, i / total)
            GLib.idle_add(self.resize_status_lbl.set_label, f"Resizing image {i+1} of {total}…")
            
            filename = os.path.basename(src_path)
            ext = os.path.splitext(filename)[1]
            dest_path = self.window.get_export_path(export_dir, filename, ext)
            
            host_src = self.window.resolve_host_path(src_path)
            host_dest = self.window.resolve_host_path(dest_path)
            
            args = list(self.window.imagemagick_cmd) + [host_src]
            
            if mode == 0:  # By Dimensions
                width = int(self.resize_width_spin.get_value())
                height = int(self.resize_height_spin.get_value())
                keep_aspect = self.resize_aspect_switch.get_active()
                
                resize_arg = f"{width}x{height}"
                if not keep_aspect:
                    resize_arg += "!"
                args += ["-resize", resize_arg]
            elif mode == 1:  # By Scale
                scale = int(self.resize_scale_spin.get_value())
                args += ["-resize", f"{scale}%"]
            elif mode == 2:  # By Target File Size
                size = int(self.resize_size_spin.get_value())
                unit_idx = self.resize_size_unit.get_active()
                unit = "kb" if unit_idx == 0 else "mb"
                args += ["-define", f"jpeg:extent={size}{unit}"]
                
            if mode != 2:
                args += ["-quality", str(quality)]
                
            args.append(dest_path)
            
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
                
        GLib.idle_add(self.on_resizing_finished, successful == total, export_dir, f"Successfully resized {successful} of {total} images.")

    def update_row_label(self, path, comparison_str):
        if path in self.row_labels:
            self.row_labels[path].set_label(comparison_str)

    def on_resizing_finished(self, success, export_dir, message):
        self.resize_progress.set_visible(False)
        self.resize_start_btn.set_sensitive(True)
        
        if success:
            friendly_path = export_dir
            home = os.path.expanduser("~")
            if export_dir.startswith(home):
                friendly_path = export_dir.replace(home, "~")
            self.resize_status_lbl.set_label(f"Success! Exported to {friendly_path}")
            self.resize_status_lbl.add_css_class("success")
        else:
            self.resize_status_lbl.set_label(message or "Some resizing operations failed.")
            self.resize_status_lbl.add_css_class("error")
