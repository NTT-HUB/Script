import tkinter as tk
from tkinter import ttk, messagebox
import threading
import queue
import time

try:
    import sounddevice as sd
    import numpy as np
except ImportError:
    raise SystemExit(
        "Thieu thu vien. Mo PowerShell va chay:\n"
        "py -m pip install sounddevice numpy"
    )


class MicTester:
    def __init__(self, root):
        self.root = root
        self.root.title("Microphone Voice Test")
        self.root.geometry("460x330")
        self.root.resizable(False, False)

        self.stream = None
        self.recording = False
        self.audio_chunks = []
        self.level_queue = queue.Queue()
        self.selected_device = tk.StringVar()
        self.status = tk.StringVar(value="Đang tắt microphone")
        self.level = tk.DoubleVar(value=0)
        self.devices = []

        ttk.Label(
            root, text="MICROPHONE VOICE TEST",
            font=("Segoe UI", 16, "bold")
        ).pack(pady=(18, 12))

        device_frame = ttk.Frame(root)
        device_frame.pack(fill="x", padx=22)

        ttk.Label(device_frame, text="Thiết bị đầu vào:").pack(anchor="w")
        self.device_box = ttk.Combobox(
            device_frame, textvariable=self.selected_device,
            state="readonly", width=52
        )
        self.device_box.pack(fill="x", pady=5)

        ttk.Button(
            device_frame, text="Làm mới danh sách mic",
            command=self.refresh_devices
        ).pack(anchor="e", pady=(0, 8))

        self.status_label = ttk.Label(
            root, textvariable=self.status,
            font=("Segoe UI", 10, "bold")
        )
        self.status_label.pack(pady=(8, 5))

        self.meter = ttk.Progressbar(
            root, maximum=100, variable=self.level, length=390
        )
        self.meter.pack(pady=5)

        self.percent_label = ttk.Label(root, text="Âm lượng: 0%")
        self.percent_label.pack()

        button_frame = ttk.Frame(root)
        button_frame.pack(pady=18)

        self.toggle_button = ttk.Button(
            button_frame, text="BẬT MIC", command=self.toggle_mic, width=16
        )
        self.toggle_button.grid(row=0, column=0, padx=6)

        self.play_button = ttk.Button(
            button_frame, text="Nghe lại", command=self.play_recording,
            width=16, state="disabled"
        )
        self.play_button.grid(row=0, column=1, padx=6)

        ttk.Button(
            root, text="Xóa bản ghi", command=self.clear_recording
        ).pack()

        ttk.Label(
            root,
            text="Bật mic để kiểm tra mức âm thanh, tắt mic để kết thúc ghi âm.",
            wraplength=420, justify="center"
        ).pack(pady=12)

        self.refresh_devices()
        self.root.after(50, self.update_meter)
        self.root.protocol("WM_DELETE_WINDOW", self.close)

    def refresh_devices(self):
        try:
            self.devices = []
            labels = []
            for index, dev in enumerate(sd.query_devices()):
                if dev["max_input_channels"] > 0:
                    label = f'{index}: {dev["name"]}'
                    self.devices.append((index, label))
                    labels.append(label)

            self.device_box["values"] = labels
            if labels:
                if self.selected_device.get() not in labels:
                    self.selected_device.set(labels[0])
            else:
                self.selected_device.set("")
                messagebox.showwarning("Không tìm thấy mic", "Windows không phát hiện thiết bị microphone.")
        except Exception as exc:
            messagebox.showerror("Lỗi", str(exc))

    def toggle_mic(self):
        if self.recording:
            self.stop_mic()
        else:
            self.start_mic()

    def start_mic(self):
        choice = self.selected_device.get()
        if not choice:
            messagebox.showwarning("Thiếu microphone", "Hãy chọn thiết bị microphone.")
            return

        device_index = int(choice.split(":", 1)[0])
        self.audio_chunks = []

        def callback(indata, frames, time_info, status):
            if status:
                pass
            chunk = indata.copy()
            self.audio_chunks.append(chunk)
            rms = float(np.sqrt(np.mean(np.square(chunk))))
            percent = min(100, rms * 350)
            try:
                self.level_queue.put_nowait(percent)
            except queue.Full:
                pass

        try:
            self.stream = sd.InputStream(
                device=device_index,
                channels=1,
                samplerate=44100,
                dtype="float32",
                callback=callback
            )
            self.stream.start()
            self.recording = True
            self.status.set("MIC ĐANG BẬT — Đang nghe...")
            self.toggle_button.config(text="TẮT MIC")
            self.device_box.config(state="disabled")
            self.play_button.config(state="disabled")
        except Exception as exc:
            self.stream = None
            messagebox.showerror(
                "Không mở được microphone",
                f"{exc}\n\nHãy kiểm tra quyền microphone trong Windows."
            )

    def stop_mic(self):
        self.recording = False
        if self.stream is not None:
            try:
                self.stream.stop()
                self.stream.close()
            except Exception:
                pass
            self.stream = None

        self.status.set("Đã tắt microphone")
        self.toggle_button.config(text="BẬT MIC")
        self.device_box.config(state="readonly")
        self.play_button.config(
            state="normal" if self.audio_chunks else "disabled"
        )

    def update_meter(self):
        latest = None
        while not self.level_queue.empty():
            try:
                latest = self.level_queue.get_nowait()
            except queue.Empty:
                break

        if latest is not None:
            self.level.set(latest)
            self.percent_label.config(text=f"Âm lượng: {latest:.0f}%")
        elif not self.recording:
            self.level.set(0)
            self.percent_label.config(text="Âm lượng: 0%")

        self.root.after(50, self.update_meter)

    def play_recording(self):
        if not self.audio_chunks:
            return

        audio = np.concatenate(self.audio_chunks, axis=0)
        def playback():
            try:
                sd.play(audio, 44100)
                sd.wait()
            except Exception as exc:
                self.root.after(
                    0, lambda: messagebox.showerror("Lỗi phát lại", str(exc))
                )

        threading.Thread(target=playback, daemon=True).start()

    def clear_recording(self):
        if self.recording:
            self.stop_mic()
        self.audio_chunks = []
        self.play_button.config(state="disabled")
        self.status.set("Đã xóa bản ghi")

    def close(self):
        if self.recording:
            self.stop_mic()
        self.root.destroy()


if __name__ == "__main__":
    window = tk.Tk()
    app = MicTester(window)
    window.mainloop()
