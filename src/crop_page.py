import os
import datetime
import threading
import subprocess
from gi.repository import Gtk, Gdk, GLib, GdkPixbuf

@Gtk.Template(resource_path='/x1da49/com/MockImage/crop-page.ui')
class MockimageCropPage(Gtk.Box):
    __gtype_name__ = 'MockimageCropPage'

    crop_state_stack = Gtk.Template.Child()
    crop_empty_page = Gtk.Template.Child()
    crop_select_btn_empty = Gtk.Template.Child()
    crop_image_select_row = Gtk.Template.Child()
    crop_aspect_row = Gtk.Template.Child()
    crop_dims_row = Gtk.Template.Child()
    crop_dest_row = Gtk.Template.Child()
    crop_dest_btn = Gtk.Template.Child()
    crop_progress = Gtk.Template.Child()
    crop_status_lbl = Gtk.Template.Child()
    crop_start_btn = Gtk.Template.Child()
    crop_area = Gtk.Template.Child()
    crop_add_btn = Gtk.Template.Child()
    crop_clear_btn = Gtk.Template.Child()

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.window = None
        self.dest_dir = None
        self.dest_manually_selected = False
        
        self.pixbuf = None
        self.image_path = None
        self.orig_w = 0
        self.orig_h = 0
        self.crop_x = 0
        self.crop_y = 0
        self.crop_w = 0
        self.crop_h = 0
        self.display_x = 0
        self.display_y = 0
        self.display_w = 0
        self.display_h = 0
        self.scale = 1.0
        self.drag_mode = None
        self.drag_start_box = (0, 0, 0, 0)

    def setup(self, window):
        self.window = window
        
        # Populate aspect ratios programmatically
        self.crop_aspect_row.set_model(Gtk.StringList.new([
            "Free / Custom", "Square (1:1)", "4:3", "16:9", "3:2", "5:4", "16:10"
        ]))
        
        # Setup crop area draw
        self.crop_area.set_draw_func(self.on_draw, None)
        
        # Setup gestures
        self.drag_gesture = Gtk.GestureDrag.new()
        self.drag_gesture.connect("drag-begin", self.on_drag_begin)
        self.drag_gesture.connect("drag-update", self.on_drag_update)
        self.drag_gesture.connect("drag-end", self.on_drag_end)
        self.crop_area.add_controller(self.drag_gesture)

        self.motion_controller = Gtk.EventControllerMotion.new()
        self.motion_controller.connect("motion", self.on_mouse_motion)
        self.crop_area.add_controller(self.motion_controller)

        # Connect signals
        self.crop_select_btn_empty.connect("clicked", lambda *_: self.window.choose_images())
        self.crop_image_select_row.connect("notify::selected", self.on_image_changed)
        self.crop_aspect_row.connect("notify::selected", self.on_aspect_changed)
        self.crop_dest_btn.connect("clicked", lambda *_: self.window.choose_folder(self.on_dest_selected))
        self.crop_start_btn.connect("clicked", lambda *_: self.start_cropping())
        self.crop_add_btn.connect("clicked", lambda *_: self.window.choose_images())
        self.crop_clear_btn.connect("clicked", lambda *_: self.window.clear_all_paths())

    def on_dest_selected(self, folder):
        self.dest_dir = folder
        self.dest_manually_selected = True
        self.crop_dest_row.set_subtitle(folder)
        self.window.save_settings()

    def on_image_changed(self, combo_row, spec):
        selected = combo_row.get_selected()
        if selected < 0 or selected >= len(self.window.image_paths):
            return
        path = self.window.image_paths[selected]
        self.load_crop_image(path)

    def on_aspect_changed(self, combo_row, spec):
        self.apply_aspect_ratio()
        self.window.save_settings()

    def load_crop_image(self, path):
        if self.image_path == path and self.pixbuf is not None:
            return
            
        self.image_path = path
        try:
            self.pixbuf = GdkPixbuf.Pixbuf.new_from_file(path)
            self.orig_w = self.pixbuf.get_width()
            self.orig_h = self.pixbuf.get_height()
            
            # Default crop box: 80% size in the center
            self.crop_w = int(self.orig_w * 0.8)
            self.crop_h = int(self.orig_h * 0.8)
            self.crop_x = int((self.orig_w - self.crop_w) / 2)
            self.crop_y = int((self.orig_h - self.crop_h) / 2)
            
            self.apply_aspect_ratio()
            self.crop_dims_row.set_subtitle(f"{self.crop_w} x {self.crop_h} (at {self.crop_x}, {self.crop_y})")
        except Exception as e:
            self.pixbuf = None
            self.crop_status_lbl.set_label(f"Failed to load image: {e}")
            self.crop_status_lbl.set_visible(True)
            self.crop_status_lbl.add_css_class("error")
            
        self.crop_area.queue_draw()

    def apply_aspect_ratio(self):
        if not self.pixbuf:
            return
            
        selected = self.crop_aspect_row.get_selected()
        ratios = [None, 1.0, 4/3, 16/9, 3/2, 5/4, 16/10]
        ratio = ratios[selected]
        
        if ratio is None:
            return
            
        cx = self.crop_x + self.crop_w / 2
        cy = self.crop_y + self.crop_h / 2
        
        new_w = self.crop_w
        new_h = new_w / ratio
        
        if new_h > self.orig_h:
            new_h = self.orig_h
            new_w = new_h * ratio
            
        if new_w > self.orig_w:
            new_w = self.orig_w
            new_h = new_w / ratio
            
        self.crop_w = int(new_w)
        self.crop_h = int(new_h)
        self.crop_x = int(max(0, min(self.orig_w - self.crop_w, cx - self.crop_w / 2)))
        self.crop_y = int(max(0, min(self.orig_h - self.crop_h, cy - self.crop_h / 2)))
        
        self.crop_dims_row.set_subtitle(f"{self.crop_w} x {self.crop_h} (at {self.crop_x}, {self.crop_y})")
        self.crop_area.queue_draw()

    # ==================== GESTURES ====================
    def on_drag_begin(self, gesture, start_x, start_y):
        if not self.pixbuf:
            return
            
        scale = self.scale
        x_offset = self.display_x
        y_offset = self.display_y
        
        screen_x = x_offset + self.crop_x * scale
        screen_y = y_offset + self.crop_y * scale
        screen_w = self.crop_w * scale
        screen_h = self.crop_h * scale
        
        handle_tolerance = 16.0
        
        self.drag_mode = None
        self.drag_start_box = (self.crop_x, self.crop_y, self.crop_w, self.crop_h)
        
        if abs(start_x - screen_x) < handle_tolerance and abs(start_y - screen_y) < handle_tolerance:
            self.drag_mode = "top-left"
        elif abs(start_x - (screen_x + screen_w)) < handle_tolerance and abs(start_y - screen_y) < handle_tolerance:
            self.drag_mode = "top-right"
        elif abs(start_x - screen_x) < handle_tolerance and abs(start_y - (screen_y + screen_h)) < handle_tolerance:
            self.drag_mode = "bottom-left"
        elif abs(start_x - (screen_x + screen_w)) < handle_tolerance and abs(start_y - (screen_y + screen_h)) < handle_tolerance:
            self.drag_mode = "bottom-right"
            
        if not self.drag_mode:
            if abs(start_y - screen_y) < handle_tolerance and screen_x <= start_x <= screen_x + screen_w:
                self.drag_mode = "top"
            elif abs(start_y - (screen_y + screen_h)) < handle_tolerance and screen_x <= start_x <= screen_x + screen_w:
                self.drag_mode = "bottom"
            elif abs(start_x - screen_x) < handle_tolerance and screen_y <= start_y <= screen_y + screen_h:
                self.drag_mode = "left"
            elif abs(start_x - (screen_x + screen_w)) < handle_tolerance and screen_y <= start_y <= screen_y + screen_h:
                self.drag_mode = "right"
                
        if not self.drag_mode:
            if screen_x <= start_x <= screen_x + screen_w and screen_y <= start_y <= screen_y + screen_h:
                self.drag_mode = "move"

    def on_drag_update(self, gesture, offset_x, offset_y):
        if not self.pixbuf or not self.drag_mode:
            return
            
        scale = self.scale
        orig_w = self.orig_w
        orig_h = self.orig_h
        
        dx = int(offset_x / scale)
        dy = int(offset_y / scale)
        
        start_x, start_y, start_w, start_h = self.drag_start_box
        
        selected = self.crop_aspect_row.get_selected()
        ratios = [None, 1.0, 4/3, 16/9, 3/2, 5/4, 16/10]
        ratio = ratios[selected]
        
        min_size = 24
        
        if self.drag_mode == "move":
            self.crop_x = max(0, min(orig_w - start_w, start_x + dx))
            self.crop_y = max(0, min(orig_h - start_h, start_y + dy))
            
        elif ratio is not None:
            if self.drag_mode == "bottom-right":
                new_w = max(min_size, min(orig_w - start_x, start_w + dx))
                new_h = new_w / ratio
                if start_y + new_h > orig_h:
                    new_h = orig_h - start_y
                    new_w = new_h * ratio
                self.crop_w = int(new_w)
                self.crop_h = int(new_h)
            elif self.drag_mode == "bottom-left":
                max_w = start_x + start_w
                new_w = max(min_size, min(max_w, start_w - dx))
                new_h = new_w / ratio
                if start_y + new_h > orig_h:
                    new_h = orig_h - start_y
                    new_w = new_h * ratio
                self.crop_x = int(max_w - new_w)
                self.crop_w = int(new_w)
                self.crop_h = int(new_h)
            elif self.drag_mode == "top-right":
                new_w = max(min_size, min(orig_w - start_x, start_w + dx))
                new_h = new_w / ratio
                if start_y + start_h - new_h < 0:
                    new_h = start_y + start_h
                    new_w = new_h * ratio
                self.crop_y = int(start_y + start_h - new_h)
                self.crop_w = int(new_w)
                self.crop_h = int(new_h)
            elif self.drag_mode == "top-left":
                max_w = start_x + start_w
                new_w = max(min_size, min(max_w, start_w - dx))
                new_h = new_w / ratio
                if start_y + start_h - new_h < 0:
                    new_h = start_y + start_h
                    new_w = new_h * ratio
                self.crop_x = int(max_w - new_w)
                self.crop_y = int(start_y + start_h - new_h)
                self.crop_w = int(new_w)
                self.crop_h = int(new_h)
            elif self.drag_mode in ["right", "bottom"]:
                new_w = max(min_size, min(orig_w - start_x, start_w + dx))
                new_h = new_w / ratio
                if start_y + new_h > orig_h:
                    new_h = orig_h - start_y
                    new_w = new_h * ratio
                self.crop_w = int(new_w)
                self.crop_h = int(new_h)
            elif self.drag_mode in ["left", "top"]:
                max_w = start_x + start_w
                new_w = max(min_size, min(max_w, start_w - dx))
                new_h = new_w / ratio
                if start_y + start_h - new_h < 0:
                    new_h = start_y + start_h
                    new_w = new_h * ratio
                self.crop_x = int(max_w - new_w)
                self.crop_y = int(start_y + start_h - new_h)
                self.crop_w = int(new_w)
                self.crop_h = int(new_h)
        else:
            if "right" in self.drag_mode or self.drag_mode == "right":
                self.crop_w = int(max(min_size, min(orig_w - start_x, start_w + dx)))
            if "left" in self.drag_mode or self.drag_mode == "left":
                max_w = start_x + start_w
                new_w = max(min_size, min(max_w, start_w - dx))
                self.crop_x = int(max_w - new_w)
                self.crop_w = int(new_w)
            if "bottom" in self.drag_mode or self.drag_mode == "bottom":
                self.crop_h = int(max(min_size, min(orig_h - start_y, start_h + dy)))
            if "top" in self.drag_mode or self.drag_mode == "top":
                max_h = start_y + start_h
                new_h = max(min_size, min(max_h, start_h - dy))
                self.crop_y = int(max_h - new_h)
                self.crop_h = int(new_h)
                
        self.crop_dims_row.set_subtitle(f"{self.crop_w} x {self.crop_h} (at {self.crop_x}, {self.crop_y})")
        self.crop_area.queue_draw()

    def on_drag_end(self, gesture, offset_x, offset_y):
        self.drag_mode = None
        self.window.save_settings()

    def on_mouse_motion(self, controller, x, y):
        if not self.pixbuf:
            return
            
        scale = self.scale
        x_offset = self.display_x
        y_offset = self.display_y
        
        screen_x = x_offset + self.crop_x * scale
        screen_y = y_offset + self.crop_y * scale
        screen_w = self.crop_w * scale
        screen_h = self.crop_h * scale
        
        handle_tolerance = 16.0
        
        hover_mode = None
        if abs(x - screen_x) < handle_tolerance and abs(y - screen_y) < handle_tolerance:
            hover_mode = "nw-resize"
        elif abs(x - (screen_x + screen_w)) < handle_tolerance and abs(y - screen_y) < handle_tolerance:
            hover_mode = "ne-resize"
        elif abs(x - screen_x) < handle_tolerance and abs(y - (screen_y + screen_h)) < handle_tolerance:
            hover_mode = "sw-resize"
        elif abs(x - (screen_x + screen_w)) < handle_tolerance and abs(y - (screen_y + screen_h)) < handle_tolerance:
            hover_mode = "se-resize"
        elif abs(y - screen_y) < handle_tolerance and screen_x <= x <= screen_x + screen_w:
            hover_mode = "n-resize"
        elif abs(y - (screen_y + screen_h)) < handle_tolerance and screen_x <= x <= screen_x + screen_w:
            hover_mode = "s-resize"
        elif abs(x - screen_x) < handle_tolerance and screen_y <= y <= screen_y + screen_h:
            hover_mode = "w-resize"
        elif abs(x - (screen_x + screen_w)) < handle_tolerance and screen_y <= y <= screen_y + screen_h:
            hover_mode = "e-resize"
        elif screen_x <= x <= screen_x + screen_w and screen_y <= y <= screen_y + screen_h:
            hover_mode = "move"
            
        if hover_mode:
            cursor = Gdk.Cursor.new_from_name(hover_mode, None)
            self.crop_area.set_cursor(cursor)
        else:
            self.crop_area.set_cursor(None)

    def on_draw(self, area, cr, width, height, data):
        if not self.pixbuf:
            return
            
        img_w = self.orig_w
        img_h = self.orig_h
        
        scale_x = width / img_w
        scale_y = height / img_h
        scale = min(scale_x, scale_y)
        
        display_w = img_w * scale
        display_h = img_h * scale
        
        x_offset = (width - display_w) / 2
        y_offset = (height - display_h) / 2
        
        self.display_x = x_offset
        self.display_y = y_offset
        self.display_w = display_w
        self.display_h = display_h
        self.scale = scale
        
        cr.save()
        cr.translate(x_offset, y_offset)
        cr.scale(scale, scale)
        Gdk.cairo_set_source_pixbuf(cr, self.pixbuf, 0, 0)
        cr.paint()
        cr.restore()
        
        screen_x = x_offset + self.crop_x * scale
        screen_y = y_offset + self.crop_y * scale
        screen_w = self.crop_w * scale
        screen_h = self.crop_h * scale
        
        cr.save()
        cr.set_source_rgba(0.0, 0.0, 0.0, 0.5)
        cr.rectangle(x_offset, y_offset, display_w, max(0.0, screen_y - y_offset))
        cr.rectangle(x_offset, screen_y + screen_h, display_w, max(0.0, (y_offset + display_h) - (screen_y + screen_h)))
        cr.rectangle(x_offset, screen_y, max(0.0, screen_x - x_offset), screen_h)
        cr.rectangle(screen_x + screen_w, screen_y, max(0.0, (x_offset + display_w) - (screen_x + screen_w)), screen_h)
        cr.fill()
        cr.restore()
        
        cr.save()
        cr.set_source_rgba(1.0, 1.0, 1.0, 1.0)
        cr.set_line_width(2.0)
        cr.rectangle(screen_x, screen_y, screen_w, screen_h)
        cr.stroke()
        
        cr.set_source_rgba(1.0, 1.0, 1.0, 0.3)
        cr.set_line_width(1.0)
        cr.set_dash([4.0, 4.0], 0.0)
        cr.move_to(screen_x + screen_w/3, screen_y)
        cr.line_to(screen_x + screen_w/3, screen_y + screen_h)
        cr.move_to(screen_x + 2*screen_w/3, screen_y)
        cr.line_to(screen_x + 2*screen_w/3, screen_y + screen_h)
        cr.move_to(screen_x, screen_y + screen_h/3)
        cr.line_to(screen_x + screen_w, screen_y + screen_h/3)
        cr.move_to(screen_x, screen_y + 2*screen_h/3)
        cr.line_to(screen_x + screen_w, screen_y + 2*screen_h/3)
        cr.stroke()
        cr.restore()
        
        cr.save()
        handle_size = 10.0
        corners = [
            (screen_x, screen_y),
            (screen_x + screen_w, screen_y),
            (screen_x, screen_y + screen_h),
            (screen_x + screen_w, screen_y + screen_h)
        ]
        edges = [
            (screen_x + screen_w/2, screen_y),
            (screen_x + screen_w/2, screen_y + screen_h),
            (screen_x, screen_y + screen_h/2),
            (screen_x + screen_w, screen_y + screen_h/2)
        ]
        
        for hx, hy in corners + edges:
            cr.set_source_rgba(0.0, 0.0, 0.0, 0.8)
            cr.rectangle(hx - handle_size/2 - 1, hy - handle_size/2 - 1, handle_size + 2, handle_size + 2)
            cr.fill()
            
            cr.set_source_rgba(1.0, 1.0, 1.0, 1.0)
            cr.rectangle(hx - handle_size/2, hy - handle_size/2, handle_size, handle_size)
            cr.fill()
        cr.restore()

    def update_ui_state(self, common_dir):
        if not self.dest_manually_selected:
            if self.window.image_paths:
                active_idx = self.crop_image_select_row.get_selected()
                if 0 <= active_idx < len(self.window.image_paths):
                    self.dest_dir = os.path.dirname(self.window.image_paths[active_idx])
                else:
                    self.dest_dir = os.path.dirname(self.window.image_paths[0])
            else:
                self.dest_dir = common_dir

        if self.dest_dir:
            self.crop_dest_row.set_subtitle(self.dest_dir)
        else:
            self.crop_dest_row.set_subtitle("No folder selected")

        if not self.window.image_paths:
            self.crop_state_stack.set_visible_child_name("empty")
            self.pixbuf = None
            self.image_path = None
        else:
            self.crop_state_stack.set_visible_child_name("loaded")
            filenames = [os.path.basename(p) for p in self.window.image_paths]
            self.crop_image_select_row.set_model(Gtk.StringList.new(filenames))
            
            selected = self.crop_image_select_row.get_selected()
            if selected < 0 or selected >= len(self.window.image_paths):
                self.crop_image_select_row.set_selected(0)
                self.load_crop_image(self.window.image_paths[0])
            else:
                self.load_crop_image(self.window.image_paths[selected])

    def start_cropping(self):
        if not self.image_path or not self.window.imagemagick_cmd:
            return
            
        if not self.dest_dir:
            return
            
        self.crop_start_btn.set_sensitive(False)
        self.crop_progress.set_fraction(0.0)
        self.crop_progress.set_visible(True)
        self.crop_status_lbl.set_label("Cropping image…")
        self.crop_status_lbl.set_visible(True)
        self.crop_status_lbl.remove_css_class("error")
        self.crop_status_lbl.remove_css_class("success")
        
        thread = threading.Thread(target=self.cropping_worker)
        thread.daemon = True
        thread.start()

    def cropping_worker(self):
        timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
        folder_name = f"crop-{timestamp}"
        export_dir = os.path.join(self.dest_dir, folder_name)
        
        try:
            os.makedirs(export_dir, exist_ok=True)
        except Exception as e:
            GLib.idle_add(self.on_crop_finished, False, None, f"Failed to create directory: {e}")
            return
            
        filename = os.path.basename(self.image_path)
        ext = os.path.splitext(filename)[1]
        dest_path = self.window.get_export_path(export_dir, filename, ext)
        
        crop_arg = f"{self.crop_w}x{self.crop_h}+{self.crop_x}+{self.crop_y}"
        
        host_src = self.window.resolve_host_path(self.image_path)
        host_dest = self.window.resolve_host_path(dest_path)
        
        args = list(self.window.imagemagick_cmd) + [
            host_src,
            "-crop", crop_arg,
            host_dest
        ]
        
        try:
            res = subprocess.run(args, capture_output=True, text=True)
            if res.returncode == 0:
                GLib.idle_add(self.on_crop_finished, True, export_dir)
            else:
                GLib.idle_add(self.on_crop_finished, False, None, f"ImageMagick failed: {res.stderr}")
        except Exception as e:
            GLib.idle_add(self.on_crop_finished, False, None, str(e))

    def on_crop_finished(self, success, export_dir, error_msg=None):
        self.crop_progress.set_visible(False)
        self.crop_start_btn.set_sensitive(True)
        
        if success:
            friendly_path = export_dir
            home = os.path.expanduser("~")
            if export_dir.startswith(home):
                friendly_path = export_dir.replace(home, "~")
            self.crop_status_lbl.set_label(f"Successfully cropped image inside {friendly_path}!")
            self.crop_status_lbl.add_css_class("success")
        else:
            self.crop_status_lbl.set_label(f"Cropping failed: {error_msg}")
            self.crop_status_lbl.add_css_class("error")
