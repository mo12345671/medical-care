"""R-peak (heartbeat) detection for the AD8232 single-lead ECG module. Pure Python: runs on MicroPython and CPython.

Simplified Pan-Tompkins pipeline, per sample (default 250 Hz):
  raw ADC -> mains notch (1-period moving average) -> band-pass ~5-20 Hz (difference of two low-pass EMAs, removes baseline wander and most 50 Hz)
  -> derivative -> square -> moving-window integration (~100 ms, newborn QRS is narrow)
  -> adaptive threshold (decaying peak tracker) -> beat at the integrated peak, refractory 200 ms
  -> R-R intervals -> BPM = 60000 / median(RR) over a sliding window
Signal quality (0..1) = regularity x signal-to-noise x coverage. Electrodes off (LO+/LO- high) -> quality 0, BPM None.
"""
import math

MIN_RR_MS = 200       # 300 bpm upper bound (newborns can exceed 200 bpm)
MAX_RR_MS = 1500      # 40 bpm lower bound
WINDOW_MS = 8000
MIN_BEATS = 4


def _median(xs):
    s = sorted(xs)
    n = len(s)
    if n == 0:
        return None
    return s[n // 2] if n % 2 else (s[n // 2 - 1] + s[n // 2]) / 2


def _alpha(cut_hz, fs):
    return 1.0 - math.exp(-2.0 * math.pi * cut_hz / fs)


class ECGBeatDetector:
    def __init__(self, fs_hz=250, mains_hz=50):
        self.fs = fs_hz
        # moving average over exactly one mains period puts a zero at 50 Hz (and its harmonics)
        self.notch_n = max(1, int(round(fs_hz / mains_hz)))
        self.a_fast = _alpha(20.0, fs_hz)
        self.a_slow = _alpha(5.0, fs_hz)
        self.win = max(3, int(0.10 * fs_hz))
        self.reset()

    def reset(self):
        self._notch = []
        self._fast = None
        self._slow = None
        self._hist = [0.0, 0.0]            # last band-pass values for the derivative
        self._ring = [0.0] * self.win      # squared values for moving-window integration
        self._ri = 0
        self._sum = 0.0
        self._peak = 0.0                   # decaying peak tracker of the integrated signal
        self._noise = 0.0                  # slow average of the integrated signal (noise floor)
        self._in_qrs = False
        self._qrs_max = 0.0
        self._qrs_t = 0
        self._last_beat = None
        self._beats = []
        self._snr = []                     # (t_ms, peak/noise) per beat
        self.leads_off = False
        self._n = 0

    def update(self, raw, t_ms, leads_off=False):
        """Feed one ADC sample. Returns True when a beat is confirmed."""
        if leads_off:
            if not self.leads_off:
                self.reset()
            self.leads_off = True
            return False
        self.leads_off = False
        self._notch.append(float(raw))
        if len(self._notch) > self.notch_n:
            self._notch.pop(0)
        x = sum(self._notch) / len(self._notch)
        if self._fast is None:
            self._fast = self._slow = x
        self._fast += self.a_fast * (x - self._fast)
        self._slow += self.a_slow * (x - self._slow)
        band = self._fast - self._slow
        d = band - self._hist[0]
        self._hist[0] = self._hist[1]
        self._hist[1] = band
        sq = d * d
        self._sum += sq - self._ring[self._ri]
        self._ring[self._ri] = sq
        self._ri = (self._ri + 1) % self.win
        y = self._sum / self.win
        self._n += 1

        # trackers: peak decays with ~2 s time constant; noise floor follows slowly
        self._peak = y if y > self._peak else self._peak * (1.0 - 1.0 / (2.0 * self.fs))
        thr = self._noise + 0.30 * (self._peak - self._noise)
        if not self._in_qrs and y < thr:
            # noise floor learns only from the signal between QRS complexes
            self._noise += (y - self._noise) / (0.5 * self.fs)
        if self._n < self.fs:               # 1 s warm-up for the filters
            return False
        beat = False
        if not self._in_qrs:
            refractory_ok = self._last_beat is None or t_ms - self._last_beat >= MIN_RR_MS
            if y > thr and refractory_ok:
                self._in_qrs, self._qrs_max, self._qrs_t = True, y, t_ms
        else:
            if y > self._qrs_max:
                self._qrs_max, self._qrs_t = y, t_ms
            if y < self._noise + 0.15 * (self._peak - self._noise) or t_ms - self._qrs_t > 150:
                self._in_qrs = False
                if self._last_beat is None or self._qrs_t - self._last_beat >= MIN_RR_MS:
                    beat = True
                    self._last_beat = self._qrs_t
                    self._beats.append(self._qrs_t)
                    self._snr.append((self._qrs_t, self._qrs_max / (self._noise + 1e-9)))
        cutoff = t_ms - WINDOW_MS
        while self._beats and self._beats[0] < cutoff:
            self._beats.pop(0)
        while self._snr and self._snr[0][0] < cutoff:
            self._snr.pop(0)
        return beat

    def _rr(self):
        return [b - a for a, b in zip(self._beats, self._beats[1:]) if MIN_RR_MS <= b - a <= MAX_RR_MS]

    def quality(self):
        if self.leads_off:
            return 0.0
        rr = self._rr()
        if len(rr) < MIN_BEATS - 1:
            return 0.0
        mean = sum(rr) / len(rr)
        cv = (sum((d - mean) ** 2 for d in rr) / len(rr)) ** 0.5 / mean
        regularity = max(0.0, min(1.0, 1.0 - (cv - 0.05) / 0.25))
        snr = _median([s for _, s in self._snr]) or 0.0
        snr_score = max(0.0, min(1.0, (math.log10(max(snr, 1.0)) - 0.7) / 0.5))   # 5x -> 0, 16x -> 1
        coverage = max(0.0, min(1.0, (len(rr) + 1) / (WINDOW_MS / mean)))
        return round(regularity * snr_score * coverage, 2)

    def bpm(self, min_quality=0.3):
        rr = self._rr()
        if self.leads_off or len(rr) < MIN_BEATS - 1 or self.quality() < min_quality:
            return None
        return int(round(60000.0 / _median(rr)))
