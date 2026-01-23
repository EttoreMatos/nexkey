import sys
import colorsys
import threading
import random
from typing import List, Dict

import mido
from PySide6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout,
    QHBoxLayout, QPushButton, QComboBox, QLabel, QSlider, QColorDialog
)
from PySide6.QtCore import Qt, QTimer, QRect, Signal, QObject
from PySide6.QtGui import (
    QPainter, QColor, QPen, QFont, QKeySequence, 
    QShortcut, QLinearGradient, QBrush
)

class VisualNote:
    def __init__(self, note: int, velocity: int, x: int, width: int, is_black: bool, color_mode: str = "colorful", custom_color: QColor = None):
        self.note = note
        self.velocity = velocity
        self.x = x
        self.width = width
        self.is_black = is_black
        self.color = self._get_note_color(note, color_mode, custom_color)
        self.y = 0
        self.height = 0

    def _get_note_color(self, note: int, color_mode: str, custom_color: QColor) -> QColor:
        if color_mode == "single" and custom_color:
            return custom_color
        else:
            hue = (note % 12) / 12.0
            r, g, b = colorsys.hsv_to_rgb(hue, 0.85, 1.0)
            return QColor(int(r * 255), int(g * 255), int(b * 255))

class Particle:
    def __init__(self, x: int, y: int, color: QColor):
        self.x = x + random.uniform(-4, 4)
        self.y = y
        self.vx = random.uniform(-0.6, 0.6)
        self.vy = random.uniform(-3.5, -1.5)
        self.life = random.randint(35, 65)
        self.size = random.uniform(1.0, 2.5)
        self.color = color

    def update(self):
        self.x += self.vx
        self.y += self.vy
        self.vy += 0.04
        self.life -= 1
        return self.life > 0

class MidiSignals(QObject):
    note_on = Signal(int, int)
    note_off = Signal(int)
    sustain_changed = Signal(bool)

class MidiVisualizer(QWidget):
    def __init__(self):
        super().__init__()
        self.scroll_speed = 6
        self.num_octaves = 7
        self.start_note = 24

        self.active_notes: Dict[int, VisualNote] = {}
        self.floating_notes: List[VisualNote] = []
        self.pressed_keys: Dict[int, int] = {}
        self.sustain_active = False
        self.particles: List[Particle] = []

        self.bg_color = QColor(10, 10, 15)
        self.piano_bg = QColor(5, 5, 5)
        
        # Configurações de cor
        self.color_mode = "colorful"  # "colorful" ou "single"
        self.custom_color = QColor(0, 255, 255)  # Cor padrão: ciano
        
        self.timer = QTimer()
        self.timer.timeout.connect(self.update)
        self.timer.start(16)

    def set_color_mode(self, mode: str):
        self.color_mode = mode
        self.update_existing_notes_colors()

    def set_custom_color(self, color: QColor):
        self.custom_color = color
        self.update_existing_notes_colors()
    
    def update_existing_notes_colors(self):
        # Atualiza cores das notas já existentes
        try:
            for note in list(self.active_notes.values()):
                note.color = note._get_note_color(note.note, self.color_mode, self.custom_color)
            for note in self.floating_notes:
                note.color = note._get_note_color(note.note, self.color_mode, self.custom_color)
        except:
            pass

    def calculate_dimensions(self):
        width = self.width()
        height = self.height()
        self.white_key_width = max(1, width // (self.num_octaves * 7))
        self.white_key_height = int(height * 0.22)
        self.black_key_width = int(self.white_key_width * 0.65)
        self.black_key_height = int(self.white_key_height * 0.62)
        self.keyboard_y = height - self.white_key_height

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.calculate_dimensions()

    def get_key_position(self, note: int):
        octave = (note - self.start_note) // 12
        note_in_octave = (note - self.start_note) % 12
        white_indices = {0: 0, 2: 1, 4: 2, 5: 3, 7: 4, 9: 5, 11: 6}
        black_offsets = {1: 0.65, 3: 1.65, 6: 3.55, 8: 4.65, 10: 5.75}
        start_octave_x = octave * 7 * self.white_key_width
        if note_in_octave in white_indices:
            return start_octave_x + white_indices[note_in_octave] * self.white_key_width, False
        elif note_in_octave in black_offsets:
            return start_octave_x + int(black_offsets[note_in_octave] * self.white_key_width), True
        return 0, False

    def add_note_on(self, note: int, velocity: int):
        x, is_black = self.get_key_position(note)
        width = self.black_key_width if is_black else self.white_key_width - 2
        
        visual_note = VisualNote(note, velocity, x, width, is_black, self.color_mode, self.custom_color)
        visual_note.y = self.keyboard_y 
        visual_note.height = 0
        
        self.active_notes[note] = visual_note
        self.pressed_keys[note] = velocity
        
        base_x = x + width // 2
        for _ in range(8):
            self.particles.append(Particle(base_x, self.keyboard_y, visual_note.color))

    def add_note_off(self, note: int):
        if note in self.active_notes:
            self.floating_notes.append(self.active_notes.pop(note))
        self.pressed_keys[note] = 0

    def draw_reference_lines(self, painter: QPainter):
        w = self.width()
        h = self.height()
        top = 0
        bottom = self.keyboard_y

        spacing = 80
        y = bottom
        while y > top:
            painter.setPen(QPen(QColor(255, 255, 255, 20), 1))
            painter.drawLine(0, int(y), w, int(y))
            y -= spacing

        for i in range(self.num_octaves * 7 + 1):
            x = i * self.white_key_width
            painter.setPen(QPen(QColor(255, 255, 255, 15), 1))
            painter.drawLine(int(x), top, int(x), bottom)

        for i in range(self.num_octaves + 1):
            x = i * 7 * self.white_key_width
            painter.setPen(QPen(QColor(255, 255, 255, 35), 2))
            painter.drawLine(int(x), top, int(x), bottom)

    def draw_central_c_label(self, painter: QPainter):
        central_c = 60 
        x, is_black = self.get_key_position(central_c)
        
        if x < 0 or x > self.width(): return

        rect = QRect(x, self.keyboard_y + self.white_key_height - 25, self.white_key_width, 20)
        
        painter.setFont(QFont("Segoe UI", 10, QFont.Bold))
        painter.setPen(QColor(10, 10, 10, 180))
        painter.drawText(rect, Qt.AlignCenter, "C4")

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing, True)
        painter.fillRect(self.rect(), self.bg_color)
        self.draw_reference_lines(painter)

        for note in self.active_notes.values():
            note.height += self.scroll_speed

        for note in self.floating_notes:
            note.y -= self.scroll_speed

        self.floating_notes = [n for n in self.floating_notes if n.y > -n.height - 100]

        all_notes = self.floating_notes + list(self.active_notes.values())
        
        for note in all_notes:
            rect = QRect(note.x, int(note.y - note.height), note.width, int(note.height))
            
            if rect.bottom() < 0: continue

            glow_color = QColor(note.color)
            for i in range(1, 4):
                glow_color.setAlpha(int(50 / i))
                painter.setPen(QPen(glow_color, i * 4))
                painter.drawRoundedRect(rect, 2, 2)

            grad = QLinearGradient(rect.topLeft(), rect.topRight())
            grad.setColorAt(0, note.color.lighter(170))
            grad.setColorAt(0.5, note.color)
            grad.setColorAt(1, note.color.darker(130))
            
            painter.setPen(Qt.NoPen)
            painter.setBrush(grad)
            painter.drawRoundedRect(rect, 2, 2)

            painter.setPen(QPen(QColor(255, 255, 255, 100), 1))
            painter.setBrush(Qt.NoBrush)
            painter.drawRoundedRect(rect, 2, 2)

        self.particles = [p for p in self.particles if p.update()]
        for p in self.particles:
            alpha = int(255 * (p.life / 60))
            painter.setBrush(QColor(255, 255, 255, alpha)) 
            painter.setPen(QPen(QColor(p.color.red(), p.color.green(), p.color.blue(), alpha), 1))
            painter.drawEllipse(int(p.x), int(p.y), p.size, p.size)

        self.draw_piano(painter)
        self.draw_central_c_label(painter)
        self.draw_sustain_icon(painter)

    def draw_piano(self, painter: QPainter):
        painter.setRenderHint(QPainter.Antialiasing, True)
        
        for i in range(self.num_octaves * 12):
            note = self.start_note + i
            x, is_black = self.get_key_position(note)
            if not is_black:
                rect = QRect(x, self.keyboard_y, self.white_key_width - 1, self.white_key_height)
                is_pressed = self.pressed_keys.get(note, 0) > 0
                
                grad = QLinearGradient(rect.topLeft(), rect.bottomLeft())
                if is_pressed:
                    c = VisualNote(note, 0, 0, 0, False, self.color_mode, self.custom_color).color
                    grad.setColorAt(0, c.darker(150)); grad.setColorAt(1, c.lighter(120))
                else:
                    grad.setColorAt(0, QColor(255, 255, 255)); grad.setColorAt(1, QColor(200, 200, 200))

                painter.setBrush(grad)
                painter.setPen(QPen(QColor(0, 0, 0, 50), 1))
                painter.drawRoundedRect(rect, 2, 2)

        for i in range(self.num_octaves * 12):
            note = self.start_note + i
            x, is_black = self.get_key_position(note)
            if is_black:
                painter.fillRect(x + 3, self.keyboard_y + 4, self.black_key_width, self.black_key_height, QColor(0, 0, 0, 100))
                rect = QRect(x, self.keyboard_y, self.black_key_width, self.black_key_height)
                is_pressed = self.pressed_keys.get(note, 0) > 0
                
                if is_pressed:
                    painter.setBrush(VisualNote(note, 0, 0, 0, True, self.color_mode, self.custom_color).color.darker(160))
                    painter.setPen(Qt.NoPen)
                    painter.drawRoundedRect(rect, 2, 2)
                else:
                    face_grad = QLinearGradient(rect.topLeft(), rect.bottomLeft())
                    face_grad.setColorAt(0, QColor(60, 60, 65)); face_grad.setColorAt(1, QColor(10, 10, 10))
                    painter.setBrush(face_grad)
                    painter.setPen(Qt.NoPen)
                    painter.drawRoundedRect(rect, 2, 2)
                    
                    top_rect = rect.adjusted(3, 0, -3, -12)
                    top_grad = QLinearGradient(top_rect.topLeft(), top_rect.bottomLeft())
                    top_grad.setColorAt(0, QColor(85, 85, 90)); top_grad.setColorAt(1, QColor(30, 30, 35))
                    painter.setBrush(top_grad)
                    painter.drawRoundedRect(top_rect, 1, 1)

                painter.setPen(QPen(Qt.black, 1))
                painter.setBrush(Qt.NoBrush)
                painter.drawRoundedRect(rect, 2, 2)

    def draw_sustain_icon(self, painter: QPainter):
        icon_w, icon_h = 70, 70
        x, y = self.width() - 100, 30
        rect = QRect(x, y, icon_w, icon_h)
        accent = QColor(0, 255, 255) if self.sustain_active else QColor(200, 200, 200, 50)
        
        if self.sustain_active:
            for i in range(1, 8):
                painter.setPen(QPen(QColor(0, 255, 255, 15 - i), i*2))
                painter.drawRoundedRect(rect, 15, 15)

        bg_grad = QLinearGradient(rect.topLeft(), rect.bottomLeft())
        bg_grad.setColorAt(0, QColor(255, 255, 255, 40)); bg_grad.setColorAt(1, QColor(255, 255, 255, 10))
        painter.setBrush(bg_grad)
        painter.setPen(QPen(accent, 2))
        painter.drawRoundedRect(rect, 15, 15)
        
        painter.setFont(QFont("Segoe UI", 24, QFont.Bold))
        painter.setPen(accent)
        painter.drawText(rect, Qt.AlignCenter, "S")

class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("NexKey")
        self.setGeometry(100, 100, 1200, 800)

        central = QWidget()
        self.setCentralWidget(central)
        layout = QVBoxLayout(central)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        # Toolbar
        control_bar = QWidget()
        control_bar.setMaximumHeight(65)
        control_bar.setStyleSheet("background-color: #1a1a1a; border-bottom: 1px solid #333;")
        ctrl_layout = QHBoxLayout(control_bar)

        self.device_combo = QComboBox()
        self.device_combo.setMinimumWidth(200)
        self.refresh_midi_devices()
        ctrl_layout.addWidget(QLabel("MIDI device:"))
        ctrl_layout.addWidget(self.device_combo)

        refresh_btn = QPushButton("🔄")
        refresh_btn.clicked.connect(self.refresh_midi_devices)
        ctrl_layout.addWidget(refresh_btn)

        ctrl_layout.addSpacing(30)
        ctrl_layout.addWidget(QLabel("Velocidade:"))
        self.speed_slider = QSlider(Qt.Horizontal)
        self.speed_slider.setRange(2, 25)
        self.speed_slider.setValue(6)
        self.speed_slider.valueChanged.connect(self.update_speed)
        ctrl_layout.addWidget(self.speed_slider)

        ctrl_layout.addSpacing(30)
        
        # Controles de cor
        ctrl_layout.addWidget(QLabel("Cores:"))
        self.color_mode_combo = QComboBox()
        self.color_mode_combo.addItems(["Colorido", "Cor Única"])
        self.color_mode_combo.currentTextChanged.connect(self.change_color_mode)
        ctrl_layout.addWidget(self.color_mode_combo)
        
        self.color_btn = QPushButton("🎨")
        self.color_btn.setFixedSize(40, 40)
        self.color_btn.setEnabled(False)
        self.color_btn.clicked.connect(self.choose_color)
        ctrl_layout.addWidget(self.color_btn)

        ctrl_layout.addStretch()
        
        full_btn = QPushButton("⤢")
        full_btn.setFixedSize(40, 40)
        full_btn.clicked.connect(self.toggle_fullscreen)
        ctrl_layout.addWidget(full_btn)

        layout.addWidget(control_bar)
        self.visualizer = MidiVisualizer()
        layout.addWidget(self.visualizer)

        self.signals = MidiSignals()
        self.signals.note_on.connect(self.visualizer.add_note_on)
        self.signals.note_off.connect(self.visualizer.add_note_off)
        self.signals.sustain_changed.connect(lambda a: setattr(self.visualizer, 'sustain_active', a))

        self.device_combo.currentTextChanged.connect(self.start_midi)
        self.start_midi()

    def update_speed(self, v): self.visualizer.scroll_speed = v

    def change_color_mode(self, mode_text):
        if mode_text == "Colorido":
            self.visualizer.set_color_mode("colorful")
            self.color_btn.setEnabled(False)
            self.color_btn.setStyleSheet("")
        else:
            self.visualizer.set_color_mode("single")
            self.color_btn.setEnabled(True)
            # Mostra a cor atual no botão
            self.color_btn.setStyleSheet(f"background-color: {self.visualizer.custom_color.name()};")

    def choose_color(self):
        # Pausa o timer durante a seleção de cor
        self.visualizer.timer.stop()
        
        color = QColorDialog.getColor(self.visualizer.custom_color, self, "Escolher Cor")
        
        # Retoma o timer
        self.visualizer.timer.start(16)
        
        if color.isValid():
            self.visualizer.set_custom_color(color)
            self.color_btn.setStyleSheet(f"background-color: {color.name()};")

    def refresh_midi_devices(self):
        self.device_combo.clear()
        names = mido.get_input_names()
        if names: self.device_combo.addItems(names)
        else: self.device_combo.addItem("Nenhum")

    def start_midi(self):
        name = self.device_combo.currentText()
        if name == "Nenhum": return
        threading.Thread(target=self.midi_loop, args=(name,), daemon=True).start()

    def midi_loop(self, name):
        try:
            with mido.open_input(name) as port:
                for msg in port:
                    if msg.type == 'note_on' and msg.velocity > 0:
                        self.signals.note_on.emit(msg.note, msg.velocity)
                    elif msg.type == 'note_off' or (msg.type == 'note_on' and msg.velocity == 0):
                        self.signals.note_off.emit(msg.note)
                    elif msg.type == 'control_change' and msg.control == 64:
                        self.signals.sustain_changed.emit(msg.value >= 64)
        except: pass

    def toggle_fullscreen(self):
        if self.isFullScreen(): self.showNormal()
        else: self.showFullScreen()

def main():
    app = QApplication(sys.argv)
    window = MainWindow()
    window.show()
    sys.exit(app.exec())

if __name__ == "__main__":
    main()