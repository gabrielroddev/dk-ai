"""Referência local da saída PulseAudio para cancelamento acústico de eco."""

import ctypes as C
import os
import shutil
import subprocess
from contextlib import ExitStack

FRAME = 640


class Microphone:
    def __init__(self):
        self.stack = ExitStack()
        self.reference = None
        self.pending = bytearray()

    def process(self, args):
        proc = self.stack.enter_context(
            subprocess.Popen(args, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
        )
        self.stack.callback(proc.kill)
        return proc.stdout

    def __enter__(self):
        try:
            if not shutil.which("parec"):
                self.stream = self.process(
                    ["arecord", "-q", "-t", "raw", "-f", "S16_LE", "-r", "16000", "-c", "1"]
                )
                return self
            args = [
                "parec",
                "--raw",
                "--format=s16le",
                "--rate=16000",
                "--channels=1",
                "--latency-msec=30",
                "--process-time-msec=20",
            ]
            self.stream = self.process(args)
            try:
                self.lib = C.CDLL("libspeexdsp.so.1")
            except OSError:
                return self
            self.lib.speex_echo_state_init.argtypes = [C.c_int, C.c_int]
            self.lib.speex_echo_state_init.restype = C.c_void_p
            self.lib.speex_echo_state_destroy.argtypes = [C.c_void_p]
            self.lib.speex_echo_ctl.argtypes = [C.c_void_p, C.c_int, C.c_void_p]
            self.lib.speex_echo_cancellation.argtypes = [
                C.c_void_p,
                C.c_char_p,
                C.c_char_p,
                C.c_void_p,
            ]
            self.state = self.lib.speex_echo_state_init(320, 6400)
            if self.state:
                self.stack.callback(self.lib.speex_echo_state_destroy, self.state)
                rate = C.c_int(16000)
                self.lib.speex_echo_ctl(self.state, 24, C.byref(rate))
                self.reference = self.process(args + ["--device=@DEFAULT_MONITOR@"])
                os.set_blocking(self.reference.fileno(), False)
                self.output = C.create_string_buffer(FRAME)
                import numpy as np

                self.np = np
                self.speaker = np.zeros(320 * 10, dtype=np.float32)
            return self
        except Exception:
            self.stack.close()
            raise

    def clean(self, frame):
        if not self.reference:
            return frame
        try:
            self.pending.extend(os.read(self.reference.fileno(), FRAME * 12))
        except BlockingIOError:
            pass
        if len(self.pending) > FRAME * 4:
            del self.pending[: len(self.pending) // FRAME * FRAME - FRAME * 3]
        ref = bytes(self.pending[:FRAME])
        if len(ref) == FRAME:
            del self.pending[:FRAME]
        else:
            ref = bytes(FRAME)
        self.lib.speex_echo_cancellation(self.state, frame, ref, self.output)
        np = self.np
        self.speaker[:-320] = self.speaker[320:]
        self.speaker[-320:] = np.frombuffer(ref, dtype="<i2")
        if np.any(self.speaker):
            mic = np.frombuffer(frame, dtype="<i2").astype(np.float32)
            energy = np.concatenate(([0.0], np.cumsum(self.speaker**2, dtype=np.float64)))
            energy = (energy[320:] - energy[:-320]) * float(mic @ mic)
            dots = np.correlate(self.speaker, mic)
            if np.any((energy > 1e6) & (dots * dots > 0.88**2 * energy)):
                return bytes(FRAME)
        return self.output.raw

    def __exit__(self, *args):
        self.stack.close()
