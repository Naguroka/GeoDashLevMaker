import pygame
import tkinter as tk
from tkinter import filedialog, simpledialog, messagebox
import statistics
import time
import json
import os

# --- Configuration ---
SCREEN_WIDTH = 1400
SCREEN_HEIGHT = 800
NUM_RECORDINGS = 2  # Set to 2 for easier testing
BG_COLOR = (10, 20, 30)
LINE_COLOR = (100, 120, 140)
TEXT_COLOR = (220, 220, 220)
RAW_TAP_COLOR = (255, 255, 255, 50)
MASTER_TAP_COLOR = (0, 255, 120)
SELECTED_TAP_COLOR = (255, 180, 0)
PLAYHEAD_COLOR = (255, 50, 50)
TRACK_BG_COLOR = (20, 35, 50, 150) # Semi-transparent track background
MASTER_TRACK_HIGHLIGHT_COLOR = (30, 50, 70, 150)
SELECTION_BOX_COLOR = (0, 150, 255, 50)
GD_NORMAL_SPEED_UNITS_PER_SEC = 285.8

class TapRecorderApp:
    """
    An advanced application to record rhythmic taps to a song,
    edit them on a multi-track timeline, and export to a
    Geometry Dash level string.
    """
    def __init__(self):
        pygame.init()
        pygame.mixer.init()
        self.screen = pygame.display.set_mode((SCREEN_WIDTH, SCREEN_HEIGHT))
        pygame.display.set_caption("Advanced Rhythm Tap to Geometry Dash Level Creator")
        self.font = pygame.font.Font(None, 36)
        self.small_font = pygame.font.Font(None, 24)
        self.clock = pygame.time.Clock()

        # --- App State ---
        self.song_path = None
        self.song_name = "untitled"
        self.song_length_ms = 0
        self.raw_recordings = []
        self.master_taps = []
        
        # --- Editor State ---
        self.selected_tap_indices = set()
        self.last_clicked_index = None
        self.is_playing = False
        self.playhead_ms = 0
        self.playback_start_time_ticks = 0
        self.playback_start_offset_ms = 0
        self.tap_sound_enabled = True
        self.is_scrubbing = False
        self.is_dragging_taps = False
        self.drag_start_pos = None
        self.drag_start_tap_values = {}
        self.selection_box = None

        self.settings = self.load_settings()
        self.hotkeys = self.parse_hotkeys(self.settings.get("hotkeys", {}))
        self.user_tap_key = None

        self.tap_sound = pygame.mixer.Sound("tap.mp3") if os.path.exists("tap.mp3") else None

    def load_settings(self):
        if not os.path.exists("config.json"):
            default_settings = {"hotkeys": {"add_tap": "backslash", "pause_recording": "p"}}
            with open("config.json", "w") as f: json.dump(default_settings, f, indent=4)
            return default_settings
        with open("config.json", "r") as f: return json.load(f)

    def parse_hotkeys(self, hotkey_dict):
        parsed = {}
        for action, key_name in hotkey_dict.items():
            try: parsed[action] = getattr(pygame, f"K_{key_name.lower()}")
            except AttributeError: print(f"Warning: Invalid key '{key_name}' in config.json.")
        return parsed

    def run(self):
        self.main_menu()
        pygame.quit()

    def main_menu(self):
        rec_button = pygame.Rect(SCREEN_WIDTH/2 - 200, SCREEN_HEIGHT/2 - 50, 400, 60)
        load_button = pygame.Rect(SCREEN_WIDTH/2 - 200, SCREEN_HEIGHT/2 + 30, 400, 60)
        while True:
            for event in pygame.event.get():
                if event.type == pygame.QUIT: return
                if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                    if rec_button.collidepoint(event.pos):
                        if self.setup_new_session():
                            if self.run_recording_sessions(): self.analyze_and_prepare_taps()
                        return
                    if load_button.collidepoint(event.pos):
                        if self.load_project(): self.run_editor()
                        return
            self.screen.fill(BG_COLOR)
            title_surf = self.font.render("Rhythm Tap to GD Creator", True, TEXT_COLOR)
            self.screen.blit(title_surf, title_surf.get_rect(center=(SCREEN_WIDTH/2, SCREEN_HEIGHT/2 - 150)))
            pygame.draw.rect(self.screen, MASTER_TAP_COLOR, rec_button, border_radius=10)
            pygame.draw.rect(self.screen, LINE_COLOR, load_button, border_radius=10)
            rec_text = self.font.render("New Recording Session", True, BG_COLOR)
            self.screen.blit(rec_text, rec_text.get_rect(center=rec_button.center))
            load_text = self.font.render("Load Project & Edit", True, TEXT_COLOR)
            self.screen.blit(load_text, load_text.get_rect(center=load_button.center))
            pygame.display.flip()
            self.clock.tick(30)

    def setup_new_session(self):
        root = tk.Tk()
        root.withdraw()
        self.song_path = filedialog.askopenfilename(title="Select a Song File", filetypes=[("Audio Files", "*.mp3 *.wav *.ogg")])
        if not self.song_path: return False
        self.song_name = os.path.splitext(os.path.basename(self.song_path))[0]
        key_name = simpledialog.askstring("Input", "Enter the key for TAPPING:", parent=root)
        if not key_name: return False
        try: self.user_tap_key = getattr(pygame, f"K_{key_name.lower()}")
        except AttributeError:
            messagebox.showerror("Error", f"Could not recognize key '{key_name}'.")
            return False
        return True

    def run_recording_sessions(self):
        for i in range(NUM_RECORDINGS):
            self.display_message(f"Get Ready for Recording {i + 1} / {NUM_RECORDINGS}", 3)
            current_taps = self.record_single_session()
            if current_taps is None: return False
            self.raw_recordings.append(current_taps)
            self.save_individual_recording(current_taps, i + 1)
            self.display_message(f"Recording {i + 1} Complete! Taps: {len(current_taps)}", 2)
        return True
    
    def save_individual_recording(self, taps, session_number):
        """Saves a single recording session to a structured file."""
        os.makedirs("recordings", exist_ok=True)
        filename = f"recordings/{self.song_name}_tap_{session_number}.json"
        try:
            with open(filename, "w") as f:
                json.dump({"taps": taps}, f, indent=4)
            print(f"Saved recording {session_number} to {filename}")
        except Exception as e:
            print(f"Error saving recording {session_number}: {e}")

    def record_single_session(self):
        taps, paused_offset, is_paused = [], 0, False
        pygame.mixer.music.load(self.song_path)
        pygame.mixer.music.play()
        start_ticks = pygame.time.get_ticks()
        recording = True
        while recording:
            if not is_paused and not pygame.mixer.music.get_busy(): recording = False
            for event in pygame.event.get():
                if event.type == pygame.QUIT: return None
                if event.type == pygame.KEYDOWN:
                    if not is_paused and event.key == self.user_tap_key:
                        taps.append(pygame.time.get_ticks() - start_ticks - paused_offset)
                        self.screen.fill((200, 200, 220)); pygame.display.flip()
                        self.screen.fill(BG_COLOR); pygame.display.flip()
                    if event.key == self.hotkeys.get('pause_recording'):
                        is_paused = not is_paused
                        if is_paused:
                            pygame.mixer.music.pause()
                            pause_start_time = pygame.time.get_ticks()
                        else:
                            pygame.mixer.music.unpause()
                            paused_offset += pygame.time.get_ticks() - pause_start_time
            self.clock.tick(200)
        return sorted(taps)

    def analyze_and_prepare_taps(self):
        if not self.raw_recordings:
            self.run_editor()
            return
        max_time = max([t for r in self.raw_recordings for t in r] or [5000])
        self.song_length_ms = max_time + 2000
        tap_counts = [len(r) for r in self.raw_recordings]
        root = tk.Tk(); root.withdraw()
        if len(set(tap_counts)) == 1:
            self.master_taps = [int(statistics.mean(t)) for t in zip(*self.raw_recordings)]
            if not messagebox.askyesno("Analysis Complete", f"All recordings have {tap_counts[0]} taps!\nI've averaged them. Open editor for adjustments?"):
                self.export_level_string(); return
        else:
            messagebox.showwarning("Discrepancy Found!", "Tap counts differ. Please create a final 'master' set in the editor.")
            self.master_taps = max(self.raw_recordings, key=len)
        self.run_editor()

    def run_editor(self):
        view_start_ms = 0
        zoom_level = max(0.01, SCREEN_WIDTH / (self.song_length_ms or 10000))
        play_btn = pygame.Rect(10, 10, 120, 40)
        sound_btn = pygame.Rect(140, 10, 200, 40)
        save_btn = pygame.Rect(SCREEN_WIDTH - 330, 10, 150, 40)
        export_btn = pygame.Rect(SCREEN_WIDTH - 170, 10, 160, 40)
        last_played_tap_idx = -1
        if self.song_path and os.path.exists(self.song_path): pygame.mixer.music.load(self.song_path)
        else: self.song_path = None
        editing = True
        while editing:
            mouse_pos = pygame.mouse.get_pos()
            keys = pygame.key.get_pressed()
            mods = pygame.key.get_mods()
            if self.is_playing:
                self.playhead_ms = (pygame.time.get_ticks() - self.playback_start_time_ticks) + self.playback_start_offset_ms
                if self.playhead_ms >= self.song_length_ms: self.toggle_playback(force_stop=True)
            for event in pygame.event.get():
                if event.type == pygame.QUIT: editing = False
                self.handle_editor_keyboard_input(event, mods)
                self.handle_editor_mouse_input(event, mods, view_start_ms, zoom_level, play_btn, sound_btn, save_btn, export_btn)
            if self.is_dragging_taps: self.update_dragged_taps(mouse_pos[0], view_start_ms, zoom_level)
            if self.selection_box: self.update_selection_box(mouse_pos, view_start_ms, zoom_level)
            if keys[pygame.K_LEFT]: view_start_ms -= 300 / zoom_level
            if keys[pygame.K_RIGHT]: view_start_ms += 300 / zoom_level
            view_start_ms = max(0, view_start_ms)
            if self.is_playing and self.tap_sound and self.tap_sound_enabled:
                last_played_tap_idx = self.play_tap_sounds(last_played_tap_idx)
            elif not self.is_playing: last_played_tap_idx = -1
            self.draw_editor_ui(view_start_ms, zoom_level, play_btn, sound_btn, save_btn, export_btn)
            pygame.display.flip()
            self.clock.tick(60)

    def handle_editor_keyboard_input(self, event, mods):
        if event.type == pygame.KEYDOWN:
            if event.key in (pygame.K_DELETE, pygame.K_BACKSPACE) and self.selected_tap_indices:
                self.master_taps = [t for i, t in enumerate(self.master_taps) if i not in self.selected_tap_indices]
                self.selected_tap_indices.clear()
                self.master_taps.sort()
            if event.key == self.hotkeys.get('add_tap'):
                self.master_taps.append(self.playhead_ms)
                self.master_taps.sort()
                self.selected_tap_indices = {self.master_taps.index(self.playhead_ms)}

    def handle_editor_mouse_input(self, event, mods, view_start_ms, zoom_level, play_btn, sound_btn, save_btn, export_btn):
        mouse_x, mouse_y = event.pos if hasattr(event, 'pos') else (0,0)
        master_track_y, track_height = 150, 60
        scrub_bar_y_end = 100
        
        if event.type == pygame.MOUSEBUTTONDOWN:
            if event.button == 1:
                if play_btn.collidepoint(event.pos): self.toggle_playback()
                elif sound_btn.collidepoint(event.pos): self.tap_sound_enabled = not self.tap_sound_enabled
                elif save_btn.collidepoint(event.pos): self.save_project()
                elif export_btn.collidepoint(event.pos): self.export_level_string()
                elif mouse_y < scrub_bar_y_end: # Scrubbing
                    self.is_scrubbing = True
                    self.update_playhead_from_mouse(mouse_x, view_start_ms, zoom_level)
                elif abs(mouse_y - master_track_y) < track_height / 2: # Master track interaction
                    self.handle_master_track_click(event, mods, view_start_ms, zoom_level)
            elif event.button == 4: zoom_level = self.zoom(zoom_level, 1.2, mouse_x, view_start_ms)[0]
            elif event.button == 5: zoom_level = self.zoom(zoom_level, 1/1.2, mouse_x, view_start_ms)[0]

        elif event.type == pygame.MOUSEMOTION:
            if self.is_scrubbing: self.update_playhead_from_mouse(mouse_x, view_start_ms, zoom_level)
        
        elif event.type == pygame.MOUSEBUTTONUP:
            if event.button == 1:
                if self.selection_box: self.finalize_selection_box(mods)
                self.is_scrubbing = False
                self.is_dragging_taps = False
                self.selection_box = None

    def handle_master_track_click(self, event, mods, view_start_ms, zoom_level):
        clicked_tap_idx = self.get_tap_at_pos(event.pos, view_start_ms, zoom_level)
        
        if clicked_tap_idx is not None:
            self.is_dragging_taps = True
            self.drag_start_pos = event.pos[0]
            self.drag_start_tap_values = {i: self.master_taps[i] for i in self.selected_tap_indices}
            
            if mods & pygame.KMOD_SHIFT and self.last_clicked_index is not None:
                start, end = sorted((self.last_clicked_index, clicked_tap_idx))
                self.selected_tap_indices.update(range(start, end + 1))
            elif mods & pygame.KMOD_CTRL:
                if clicked_tap_idx in self.selected_tap_indices: self.selected_tap_indices.remove(clicked_tap_idx)
                else: self.selected_tap_indices.add(clicked_tap_idx)
            elif clicked_tap_idx not in self.selected_tap_indices:
                self.selected_tap_indices = {clicked_tap_idx}
            
            self.last_clicked_index = clicked_tap_idx
        else: # Clicked on empty space
            if not (mods & pygame.KMOD_SHIFT or mods & pygame.KMOD_CTRL):
                self.selected_tap_indices.clear()
            self.selection_box = pygame.Rect(event.pos[0], event.pos[1], 0, 0)

    def get_tap_at_pos(self, pos, view_start_ms, zoom_level):
        for i, tap_ms in enumerate(self.master_taps):
            tap_x = (tap_ms - view_start_ms) * zoom_level
            if abs(tap_x - pos[0]) < 8: return i
        return None

    def update_dragged_taps(self, mouse_x, view_start_ms, zoom_level):
        dx = mouse_x - self.drag_start_pos
        delta_ms = dx / zoom_level
        for idx in self.selected_tap_indices:
            original_val = self.drag_start_tap_values.get(idx, self.master_taps[idx])
            self.master_taps[idx] = max(0, int(original_val + delta_ms))
        self.master_taps.sort()
        new_indices = {self.master_taps.index(val) for val in [max(0, int(v + delta_ms)) for v in self.drag_start_tap_values.values()]}
        self.selected_tap_indices = new_indices

    def update_selection_box(self, mouse_pos, view_start_ms, zoom_level):
        self.selection_box.width = mouse_pos[0] - self.selection_box.x
        self.selection_box.height = mouse_pos[1] - self.selection_box.y

    def finalize_selection_box(self, mods):
        box = self.selection_box.normalize()
        if not (mods & pygame.KMOD_SHIFT or mods & pygame.KMOD_CTRL):
            self.selected_tap_indices.clear()
        for i, tap_ms in enumerate(self.master_taps):
            tap_x = (tap_ms - view_start_ms) * zoom_level
            if box.collidepoint(tap_x, 150):
                self.selected_tap_indices.add(i)
        self.selection_box = None

    def update_playhead_from_mouse(self, mouse_x, view_start_ms, zoom_level):
        self.playhead_ms = max(0, int(view_start_ms + mouse_x / zoom_level))
        if self.is_playing:
            self.playback_start_offset_ms = self.playhead_ms
            self.playback_start_time_ticks = pygame.time.get_ticks()
            pygame.mixer.music.play(start=self.playhead_ms / 1000.0)

    def zoom(self, zoom_level, factor, mouse_x, view_start_ms):
        old_zoom = zoom_level
        zoom_level = max(0.0001, zoom_level * factor)
        view_start_ms += mouse_x / old_zoom - mouse_x / zoom_level
        return zoom_level, view_start_ms

    def play_tap_sounds(self, last_played_idx):
        current_tap_idx = -1
        for i, tap_ms in enumerate(self.master_taps):
            if tap_ms <= self.playhead_ms: current_tap_idx = i
            else: break
        if current_tap_idx > last_played_idx:
            self.tap_sound.play()
        return current_tap_idx

    def draw_editor_ui(self, view_start_ms, zoom_level, play_btn, sound_btn, save_btn, export_btn):
        self.screen.fill(BG_COLOR)
        track_height, track_spacing, master_track_y = 60, 10, 150
        
        # Draw Master Track
        master_rect = pygame.Rect(0, master_track_y - track_height/2, SCREEN_WIDTH, track_height)
        pygame.draw.rect(self.screen, MASTER_TRACK_HIGHLIGHT_COLOR, master_rect)
        pygame.draw.line(self.screen, LINE_COLOR, (0, master_track_y), (SCREEN_WIDTH, master_track_y), 1)
        self.screen.blit(self.small_font.render("MASTER", True, MASTER_TAP_COLOR), (10, master_track_y - 25))
        for i, tap_ms in enumerate(self.master_taps):
            x = (tap_ms - view_start_ms) * zoom_level
            if 0 < x < SCREEN_WIDTH:
                color = SELECTED_TAP_COLOR if i in self.selected_tap_indices else MASTER_TAP_COLOR
                pygame.draw.line(self.screen, color, (x, master_track_y - 20), (x, master_track_y + 20), 2)

        # Draw Raw Tracks
        for i, rec in enumerate(self.raw_recordings):
            track_y = master_track_y + track_height + 20 + i * (track_height + track_spacing)
            if track_y > SCREEN_HEIGHT: break
            track_rect = pygame.Rect(0, track_y - track_height/2, SCREEN_WIDTH, track_height)
            pygame.draw.rect(self.screen, TRACK_BG_COLOR, track_rect)
            pygame.draw.line(self.screen, LINE_COLOR, (0, track_y), (SCREEN_WIDTH, track_y), 1)
            self.screen.blit(self.small_font.render(f"Rec {i+1}", True, TEXT_COLOR), (10, track_y - 25))
            for tap_ms in rec:
                x = (tap_ms - view_start_ms) * zoom_level
                if 0 < x < SCREEN_WIDTH: pygame.draw.line(self.screen, RAW_TAP_COLOR, (x, track_y - 15), (x, track_y + 15), 1)

        if self.selection_box: pygame.draw.rect(self.screen, SELECTION_BOX_COLOR, self.selection_box.normalize(), 2)
        
        playhead_x = (self.playhead_ms - view_start_ms) * zoom_level
        if 0 < playhead_x < SCREEN_WIDTH: pygame.draw.line(self.screen, PLAYHEAD_COLOR, (playhead_x, 70), (playhead_x, SCREEN_HEIGHT), 1)

        pygame.draw.rect(self.screen, (5, 10, 15), (0, 0, SCREEN_WIDTH, 70))
        pygame.draw.rect(self.screen, LINE_COLOR, play_btn, border_radius=8)
        self.screen.blit(self.font.render("PAUSE" if self.is_playing else "PLAY", True, TEXT_COLOR), self.font.render("PAUSE" if self.is_playing else "PLAY", True, TEXT_COLOR).get_rect(center=play_btn.center))
        pygame.draw.rect(self.screen, MASTER_TAP_COLOR if self.tap_sound_enabled else LINE_COLOR, sound_btn, border_radius=8)
        self.screen.blit(self.font.render(f"Tap Sound: {'ON' if self.tap_sound_enabled else 'OFF'}", True, BG_COLOR), self.font.render(f"Tap Sound: {'ON' if self.tap_sound_enabled else 'OFF'}", True, BG_COLOR).get_rect(center=sound_btn.center))
        pygame.draw.rect(self.screen, LINE_COLOR, save_btn, border_radius=8)
        self.screen.blit(self.font.render("Save Project", True, TEXT_COLOR), self.font.render("Save Project", True, TEXT_COLOR).get_rect(center=save_btn.center))
        pygame.draw.rect(self.screen, MASTER_TAP_COLOR, export_btn, border_radius=8)
        self.screen.blit(self.font.render("Export to GD", True, BG_COLOR), self.font.render("Export to GD", True, BG_COLOR).get_rect(center=export_btn.center))

    def toggle_playback(self, force_stop=False):
        if not self.song_path: return
        if self.is_playing or force_stop:
            self.is_playing = False
            self.playback_start_offset_ms = self.playhead_ms
            pygame.mixer.music.stop()
        else:
            self.is_playing = True
            self.playback_start_time_ticks = pygame.time.get_ticks()
            pygame.mixer.music.play(start=self.playback_start_offset_ms / 1000.0)

    def save_project(self):
        root = tk.Tk(); root.withdraw()
        path = filedialog.asksaveasfilename(defaultextension=".json", filetypes=[("Tap Project", "*.json")])
        if not path: return
        data = {"song_path": self.song_path, "raw_recordings": self.raw_recordings, "master_taps": self.master_taps}
        with open(path, "w") as f: json.dump(data, f, indent=4)
        messagebox.showinfo("Success", f"Project saved to {os.path.basename(path)}")

    def load_project(self):
        root = tk.Tk(); root.withdraw()
        path = filedialog.askopenfilename(filetypes=[("Tap Project", "*.json")])
        if not path: return False
        with open(path, "r") as f: data = json.load(f)
        self.song_path = data.get("song_path")
        self.raw_recordings = data.get("raw_recordings", [])
        self.master_taps = data.get("master_taps", [])
        all_taps = self.master_taps + [t for r in self.raw_recordings for t in r]
        self.song_length_ms = max(all_taps) + 2000 if all_taps else 10000
        return True

    def export_level_string(self):
        if not self.master_taps: messagebox.showwarning("Export Failed", "No master taps to export!"); return
        header = "kS38,1,"
        objects = [f"1,3,2,{int(t/1000.0 * GD_NORMAL_SPEED_UNITS_PER_SEC)},3,48" for t in self.master_taps]
        level_str = header + ";".join(objects) + ";"
        with open("level_string.txt", "w") as f: f.write(level_str)
        messagebox.showinfo("Export Successful!", "Level saved to 'level_string.txt'!")

    def display_message(self, text, duration_sec):
        start_time = time.time()
        while time.time() - start_time < duration_sec:
            for event in pygame.event.get():
                if event.type == pygame.QUIT: return
            self.screen.fill(BG_COLOR)
            msg_surf = self.font.render(text, True, TEXT_COLOR)
            self.screen.blit(msg_surf, msg_surf.get_rect(center=(SCREEN_WIDTH/2, SCREEN_HEIGHT/2)))
            pygame.display.flip()
            self.clock.tick(30)

if __name__ == "__main__":
    app = TapRecorderApp()
    app.run()
