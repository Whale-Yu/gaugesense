# -*- coding: utf-8 -*-
"""YuProject 主应用：指针式仪表智能读数与预警（松果CAM/MaixCAM2）。

运行前: systemctl stop launcher
运行:   cd /root/gaugesense && python3 app/main.py
"""
import json
import os
import sys
import threading
import time

sys.path.insert(0, '/root/gaugesense')

import numpy as np

from maix import app, camera, display, image, nn

from core.alarm import AlarmChecker, LEVEL_NAME, NORMAL, LOW, HIGH, thresholds_for
from core.history import CsvLogger, MeterHistory
from core.pipeline import PoseEstimator
from core import settings as st
from core.settings import t
from core import stats
from core.resource import ResourceMonitor
from core.reader import compute_gauge_reading
from services import map_client, notifier
from services.tts import get_speaker, synthesize_wav, PRESET_HIGH, PRESET_LOW
from ui import overlay, pages

CONFIG = '/root/gaugesense/config/specs.json'
DET_MUD = '/root/gaugesense/models/detect640/model_13059.mud'
POSE_ONNX = '/root/gaugesense/models/pose_v3_320.onnx'

LOST_SECONDS = 3.0       # 丢失多久后移除跟踪


class MeterTrack:
    """单块表的跟踪状态。类别由近期检测多数投票决定（INT8 下类别会抖动）。"""

    _next_id = 1

    def __init__(self, cls, box):
        self.id = MeterTrack._next_id
        MeterTrack._next_id += 1
        self.cls_votes = [cls]
        self.box = box
        self.kpts = None
        self.reading = None
        self.readings = []  # 最近合法读数（中值平滑）
        self.seen = True  # 新建即视为已消费当前检测
        self.last_pose_t = 0.0
        self.last_seen = time.time()
        self.created_at = time.time()
        self.pose_score = 0.0
        self.history = MeterHistory()
        self.spec_done = False       # MiniCPM-V 规格识别是否已尝试
        self.cloud_spec = None       # {'full_scale', 'unit', 'name', 'condition'}，None 则用本地类别

    @property
    def cls(self):
        return max(set(self.cls_votes), key=self.cls_votes.count)

    def vote(self, cls):
        self.cls_votes.append(cls)
        if len(self.cls_votes) > 15:
            self.cls_votes.pop(0)


def iou(a, b):
    ax1, ay1, ax2, ay2 = a[0], a[1], a[0] + a[2], a[1] + a[3]
    bx1, by1, bx2, by2 = b[0], b[1], b[0] + b[2], b[1] + b[3]
    ix = max(0, min(ax2, bx2) - max(ax1, bx1))
    iy = max(0, min(ay2, by2) - max(ay1, by1))
    inter = ix * iy
    union = a[2] * a[3] + b[2] * b[3] - inter
    return inter / union if union else 0.0


def spec_of(tr, specs, fs_map):
    """该表的有效规格：MiniCPM-V 云端识别优先，本地类别兜底。返回 (满量程, 单位, 标签)。"""
    if tr.cloud_spec:
        fs, unit = tr.cloud_spec['full_scale'], tr.cloud_spec['unit']
        return fs, unit, f'{fs:g}{unit}(AI)'
    s = specs[tr.cls]
    return s['full_scale'], s['unit'], s['label']


class _PoseWorker(threading.Thread):
    """后台关键点工作线程：只保留每个跟踪最新一份 ROI，连续消化。"""

    def __init__(self, job_fn):
        super().__init__(daemon=True)
        self._job_fn = job_fn
        self._slots = {}          # track_id -> (track, arr, ox, oy, w, h) 最新 ROI
        self._order = []          # 轮询顺序
        self._cv = threading.Condition()
        self._alive = True

    def submit(self, tr, arr, ox, oy, w, h):
        with self._cv:
            if tr.id not in self._slots:
                self._order.append(tr.id)
            self._slots[tr.id] = (tr, arr, ox, oy, w, h)
            self._cv.notify()

    def drop(self, track_ids):
        with self._cv:
            for i in track_ids:
                self._slots.pop(i, None)
                if i in self._order:
                    self._order.remove(i)

    def run(self):
        while self._alive:
            with self._cv:
                while self._alive and not self._slots:
                    self._cv.wait(0.5)
                if not self._slots:
                    continue
                # 轮询取一个（跳过已被覆盖也无妨，slot 总是最新）
                tid = next((i for i in self._order if i in self._slots), None)
                if tid is None:
                    continue
                job = self._slots.pop(tid)
            self._job_fn(job)


def _in_rect(x, y, r):
    return r[0] <= x <= r[0] + r[2] and r[1] <= y <= r[1] + r[3]


def _uptime_text():
    """运行时长：x天x小时x分钟x秒（随界面语言）。"""
    d, h, m, sec = ResourceMonitor.uptime_parts()
    if st.LANG == 'zh':
        return f'{d}天{h}小时{m}分钟{sec}秒'
    return f'{d}d {h}h {m}m {sec}s'


def _kpts_spread_ok(kpts, w, h, ratio=0.25):
    """防御失效：四点挤成一团(半径和 < 裁剪区对角线 ratio 倍)视为无效。"""
    import math
    (cx, cy), (sx, sy), (ex, ey), _ = kpts[:4]
    d1 = math.hypot(cx - sx, cy - sy)
    d2 = math.hypot(cx - ex, cy - ey)
    return d1 + d2 >= ratio * math.hypot(w, h)


def even_crop(img, x, y, w, h):
    """裁剪并保证宽高为偶数（OpenCV 色彩转换要求），越界自动收边。"""
    W, H = img.width(), img.height()
    x, y = max(0, int(x)), max(0, int(y))
    w, h = min(int(w), W - x), min(int(h), H - y)
    if w < 2 or h < 2:
        return None
    return img.crop(x & ~1, y & ~1, w & ~1, h & ~1)


def main():
    cfg = json.load(open(CONFIG, encoding='utf-8'))
    specs = {s['class_id']: s for s in cfg['specs']}
    fs_map = {cid: s['full_scale'] for cid, s in specs.items()}

    pages.load_fonts()
    cfg_set = st.load()
    st.set_lang(cfg_set['ui']['lang'])

    def persist_settings():
        """任一设置变更后即时保存并应用（语言/自启，自启仅在状态变化时操作系统服务）。"""
        st.save(cfg_set)
        st.set_lang(cfg_set['ui']['lang'])
        from core import autostart
        want = bool(cfg_set['ui']['autostart'])
        if want != autostart.is_enabled():
            autostart.apply(want)

    set_dirty = False  # 兼容旧签名，已改为即时保存
    set_sel = 0
    resmon = ResourceMonitor()
    set_offset = 0            # 设置页滚动像素
    set_drag_y = None         # 拖动起点
    set_drag_moved = 0
    picker = None             # {'key', 'values', 'idx', 'offset', 'drag_y', 'moved'}

    cam = camera.Camera(640, 480)
    disp = display.Display()
    detector = nn.YOLOv8(DET_MUD)
    poser = PoseEstimator(POSE_ONNX)
    logger = CsvLogger()
    speaker = get_speaker()
    tracks = []

    def pose_job(job):
        """后台线程：ROI -> 关键点 -> 合法读数写回 track（读数/预警仍在主循环消费）。"""
        tr, arr, ox, oy, w, h = job
        try:
            kpts, score = poser.infer(arr, is_rgb=True)
        except Exception:
            return
        if tr not in tracks:
            return  # 跟踪已移除
        tr.pose_score = score
        if kpts is None or score < float(cfg_set['pose']['conf_th']) or not _kpts_spread_ok(kpts, w, h, float(cfg_set['pose']['spread_min'])):
            return
        eff_fs, _, _ = spec_of(tr, specs, fs_map)
        full_kpts = [[kx + ox, ky + oy] for kx, ky in kpts]
        raw = compute_gauge_reading(full_kpts, eff_fs)
        if not -0.02 <= raw / eff_fs <= float(cfg_set['pose']['ratio_max']):  # 合法性过滤
            return
        tr.kpts = full_kpts
        tr.readings.append(raw)
        if len(tr.readings) > 5:
            tr.readings.pop(0)
        tr.reading = sorted(tr.readings)[len(tr.readings) // 2]  # 中值平滑
        tr.history.add(tr.reading)
        # 读到有效读数即记录（数据概览/趋势数据源）
        _, _, lb = spec_of(tr, specs, fs_map)
        lv = tr.checker.state if tr.checker else 0
        logger.log(tr.id, lb, eff_fs, tr.reading, LEVEL_NAME[lv])

    pose_worker = _PoseWorker(pose_job)
    pose_worker.start()
    print(f'应用启动 v6[按钮{len(pages.BTN_KEYS)}]：检测(NPU) + 关键点(CPU) + 读数 + 预警')

    frame_no = 0
    dets = []
    DEMO = os.environ.get('GAUGE_DEMO') == '1'
    if DEMO:
        sys.path.insert(0, '/root/gaugesense/tools')
        from demo_recorder import DemoRecorder
        recorder = DemoRecorder(duration=90)
        print('[demo] 演示录制开始 90s')
    data_day = time.localtime()   # 数据概览当前查看日期
    data_zoom = False             # 图表放大态

    # 预热：onnxruntime 加载后首次 NPU 推理会静默失败，丢弃前两次结果
    time.sleep(0.5)
    warm = cam.read()
    for _ in range(2):
        detector.detect(warm, conf_th=0.5)

    from maix import touchscreen
    ts = touchscreen.TouchScreen()
    page = 'monitor'          # monitor / log / summary
    summary_lines = []
    summary_time = ''
    pending_speak = [None, None]  # [文本, 兜底]：先画帧再合成播放（合成卡主线程）
    summary_scope_idx = 0
    summary_busy = False
    summary_gen = None
    log_rows = []
    log_page = 0
    bind_msg = t('请将飞书机器人二维码对准摄像头', 'point camera at QR')
    log_snap_rects = []   # 当前页各行快照按钮 (rect, path)
    snap_view_path = ''   # 正在查看的快照路径
    SUMMARY_SCOPES = [
        (t('最近30条', 'Last 30 rows'), t('最近30条', 'Last 30 rows')),
        (t('最近1小时', 'Last hour'), t('Last hour', 'Last hour')),
        (t('当天', 'Today'), t('Today', 'Today')),
    ]
    prev_pressed = False

    def read_log_rows():
        rows = []
        try:
            with open('/root/gaugesense/logs/readings.csv', encoding='utf-8') as f:
                lines = [l.strip() for l in f if l.strip()][1:]
            alarm_lines = [l for l in lines if len(l.split(',')) >= 7 and l.split(',')[5] in ('高于阈值', '低于阈值')
                           and l.split(',')[6].strip()]
            for l in alarm_lines[::-1]:
                parts = l.split(',')
                if len(parts) >= 6:
                    snap = parts[6] if len(parts) > 6 else ''
                    rows.append((parts[0][5:], parts[2], parts[4], parts[5], snap))
        except Exception:
            pass
        return rows

    def _summary_rows(scope_idx):
        """按范围取 CSV 行。0=最近30条 1=最近1小时 2=当天。"""
        try:
            with open('/root/gaugesense/logs/readings.csv', encoding='utf-8') as f:
                lines = [l.strip() for l in f if l.strip()][1:]
        except Exception:
            return []
        if scope_idx == 0:
            return lines[-30:]
        if scope_idx == 1:
            import datetime as _dt
            cutoff = time.time() - 3600

            def ts_of(l):
                try:
                    return _dt.datetime.strptime(l.split(',')[0], '%Y-%m-%d %H:%M:%S').timestamp()
                except Exception:
                    return 0
            return [l for l in lines if ts_of(l) >= cutoff]
        return [l for l in lines if l.startswith(time.strftime('%Y-%m-%d'))]

    def start_summary_gen():
        """主线程：签名请求；工作线程发送；完成后由主循环收尾。"""
        nonlocal summary_busy, summary_gen
        rows = _summary_rows(summary_scope_idx)
        NL = chr(10)
        # 本地按规格聚合，喂给模型结构化事实（避免它复述无意义的表编号）
        agg = {}
        alarm_details = []
        for l in rows:
            parts = l.split(',')
            if len(parts) < 6:
                continue
            ts_, spec, reading, status = parts[0], parts[2], parts[4], parts[5]
            try:
                reading = float(reading)
            except ValueError:
                continue
            a = agg.setdefault(spec, {'n': 0, 'mx': None, 'mn': None, 'sm': 0.0, 'al': 0})
            a['n'] += 1
            a['sm'] += reading
            a['mx'] = reading if a['mx'] is None else max(a['mx'], reading)
            a['mn'] = reading if a['mn'] is None else min(a['mn'], reading)
            if status in ('高于阈值', '低于阈值'):
                a['al'] += 1
                if len(alarm_details) < 8:
                    hm = ts_.split(' ')[1] if ' ' in ts_ else ts_
                    alarm_details.append(f'{hm} {spec} 读数{reading:g} {status}')
        stat_lines = []
        for spec, a in agg.items():
            avg = a['sm'] / a['n']
            stat_lines.append(f"{spec}: 记录{a['n']}条, 平均{avg:.2f}, 最高{a['mx']:.2f}, "
                              f"最低{a['mn']:.2f}, 告警{a['al']}次")
        prompt = ('以下是指针仪表巡检数据的统计与告警明细：' + NL
                  + NL.join(stat_lines) + NL
                  + (NL.join(alarm_details) if alarm_details else '近期无告警。') + NL
                  + '请严格按以下格式输出：对数据中出现的每个规格，单独一行输出"【规格】该规格的情况"；'
                    '最后单独一行输出"【总体】总体状态与建议"。不要提及表编号，总字数不超过140字。')
        try:
            req = map_client.make_text_request(prompt, model=map_client.text_model())
        except Exception as e:
            summary_lines = [f'{type(e).__name__}: ' + t('生成失败', 'failed'),
                             t('（网络或服务不可用）', '(network unavailable)')]
            summary_time = time.strftime('%H:%M:%S')
            return
        summary_gen = {'req': req, 'done': False, 'text': None, 'err': None}
        summary_busy = True

        def _worker():
            try:
                summary_gen['text'] = map_client.send_text_request(summary_gen['req'])
            except Exception as e:
                summary_gen['text'] = None
                summary_gen['err'] = type(e).__name__
            summary_gen['done'] = True
        threading.Thread(target=_worker, daemon=True).start()

    def _scope_label():
        return SUMMARY_SCOPES[summary_scope_idx][0 if st.LANG == 'zh' else 1]

    while not app.need_exit():
        img = cam.read()
        if DEMO:
            recorder.add_cam(img)
        frame_no += 1
        now = time.time()

        # 0) 触屏路由（所有页面通用）
        tx, ty, pressed = ts.read()[:3]
        if pressed and not prev_pressed:
            prev_pressed = True
            hit = None
            if page == 'monitor':
                for i in range(len(pages.BTN_KEYS)):
                    bx, by, bw, bh = pages.btn_rect(i)
                    if bx <= tx <= bx + bw and by <= ty <= by + bh:
                        hit = i
                        break
            elif page == 'log':
                hit = None
                for rect, path in log_snap_rects:
                    if _in_rect(tx, ty, rect):
                        snap_view_path = path
                        hit = 'snapview'
                        break
                if hit is None and _in_rect(tx, ty, pages.LOG_PREV_RECT):
                    hit = 'log_prev'
                elif hit is None and _in_rect(tx, ty, pages.LOG_NEXT_RECT):
                    hit = 'log_next'
                elif hit is None and _in_rect(tx, ty, pages.BACK_RECT):
                    hit = 'back'
            elif page == 'summary' and _in_rect(tx, ty, pages.REGEN_RECT):
                hit = 'regen'
            elif page == 'summary' and _in_rect(tx, ty, pages.SCOPE_RECT):
                hit = 'scope'
            elif page == 'bind' and _in_rect(tx, ty, pages.BIND_UNBIND_RECT):
                hit = 'unbind'
            elif page == 'bind' and _in_rect(tx, ty, pages.BIND_TEST_RECT):
                hit = 'testpush'
            elif page == 'bind' and _in_rect(tx, ty, pages.BIND_RESCAN_RECT):
                hit = 'rescan'
            elif _in_rect(tx, ty, pages.BACK_RECT):
                hit = 'back'
                # 设置已即时保存，直接返回
            if hit == 0:      # 数据概览
                page = 'data'
            elif hit == 1:      # 巡检摘要
                page = 'summary'
                start_summary_gen()
            elif hit == 2:      # 告警记录
                log_rows = read_log_rows()
                log_page = 0
                page = 'log'
            elif hit == 3:      # 资源监控
                page = 'res'
            elif hit == 4:    # 设置
                page = 'settings'
            elif hit == 5:    # 退出
                break
            elif hit == 'snapview':
                page = 'snap'
            elif hit == 'log_prev':
                log_page = max(0, log_page - 1)
            elif hit == 'log_next':
                log_page = min(max(1, (len(log_rows) + 9) // 10) - 1, log_page + 1)
            elif hit == 'scope':
                if not summary_busy and picker is None:
                    labels = [e[0] for e in SUMMARY_SCOPES]
                    picker = {'ctx': 'summary', 'key': '__scope__', 'name': t('数据范围', 'Data scope'),
                              'values': labels, 'idx': summary_scope_idx,
                              'offset': summary_scope_idx * pages.PICK_ROW_H,
                              'drag_y': None, 'moved': 0}
            elif hit == 'unbind':
                notifier.clear_webhook()
                bind_msg = t('已解绑，可重新扫码绑定', 'Unbound; rescan to bind')
            elif hit == 'testpush':
                ok = notifier.test_push()
                bind_msg = t('测试消息已推送' if ok else '推送失败，检查网络', 'sent' if ok else 'push failed')
            elif hit == 'rescan':
                notifier.clear_webhook()
                bind_msg = t('已退出绑定，请扫描新的机器人二维码', 'scan the new QR')
            elif hit == 'regen':
                if not summary_busy:
                    start_summary_gen()
            elif hit == 'back':
                page = 'log' if page == 'snap' else 'monitor'
        elif not pressed:
            prev_pressed = False

        if page == 'data':
            rows_d = stats.load_day(stats.date_str(data_day))
            groups_d = stats.summarize(rows_d)
            ts_all = [r['t'] for r in rows_d] or [0, 86399]
            t0d, t1d = min(ts_all) // 3600 * 3600, max(max(ts_all) + 3599, min(ts_all) + 3600) // 3600 * 3600
            canvas = image.Image(pages.W, pages.H, image.Format.FMT_RGB888)
            lbl = time.strftime('%Y-%m-%d', data_day)
            if data_zoom:
                canvas.draw_rect(0, 0, pages.W, pages.H, pages.C_BG, -1)
                canvas.draw_string(90, 10, lbl + st.t(' 读数趋势', ' Trend'), pages.C_TEXT, 1.3)
                pages.draw_chart(canvas, 8, 44, pages.W - 16, pages.H - 100,
                                 groups_d, t0d, t1d, '', big=True)
            else:
                chart_rect, nav_l, nav_r = pages.draw_data_page(canvas, lbl, groups_d, len(rows_d), t0d, t1d)
            pages.draw_back_btn(canvas)
            disp.show(canvas)
            tx2, ty2, pr2 = ts.read()[:3]
            if pr2 and not prev_pressed:
                prev_pressed = True
                if _in_rect(tx2, ty2, pages.BACK_RECT):
                    if data_zoom:
                        data_zoom = False
                    else:
                        page = 'monitor'
                elif not data_zoom and _in_rect(tx2, ty2, nav_l):
                    data_day = stats.shift_day(data_day, -1)
                elif not data_zoom and _in_rect(tx2, ty2, nav_r):
                    nxt = stats.shift_day(data_day, 1)
                    if stats.date_str(nxt) <= time.strftime('%Y-%m-%d'):
                        data_day = nxt
                elif not data_zoom and _in_rect(tx2, ty2, chart_rect):
                    data_zoom = True
            elif not pr2:
                prev_pressed = False
            continue

        if page == 'res':
            snap = resmon.snapshot(2.0)
            mu, mu_mb, mt_mb = snap['mem']
            du, du_gb, dt_gb = snap['disk']
            temp, cpu = snap['temp'], snap['cpu']
            npu = snap['npu']
            bars = [(t('CPU 使用率', 'CPU'), cpu, f'{cpu:g}%' if cpu is not None else '--'),
                    (t('NPU 负载', 'NPU'), npu, f'{npu}%' if npu is not None else '--'),
                    (t('内存占用', 'Memory'), mu, f'{mu}% {mu_mb}/{mt_mb}M')]
            infos = [(t('SoC 温度', 'SoC Temp'), f'{temp:.1f} ℃' if temp is not None else 'N/A'),
                     (t('磁盘空间', 'Disk'), f'{du}% {du_gb}/{dt_gb}G'),
                     (t('运行时长', 'Uptime'), _uptime_text()),
                     (t('巡检日志', 'CSV Log'), f"{snap['csv_kb']:.0f} KB")]
            canvas = image.Image(pages.W, pages.H, image.Format.FMT_RGB888)
            pages.draw_res_page(canvas, bars, infos)
            pages.draw_back_btn(canvas)
            disp.show(canvas)
            continue

        if page == 'snap':
            canvas = image.Image(pages.W, pages.H, image.Format.FMT_RGB888)
            canvas.draw_rect(0, 0, pages.W, pages.H, pages.C_BG, -1)
            if snap_view_path and os.path.exists(snap_view_path):
                try:
                    simg = image.load(snap_view_path)
                    scale = min(640 / simg.width(), 420 / simg.height())
                    nw = int(simg.width() * scale) // 2 * 2
                    nh = int(simg.height() * scale) // 2 * 2
                    canvas.draw_image((640 - nw) // 2, 56, simg.resize(nw, nh))
                    canvas.draw_string(20, 20, t('告警快照', 'Snapshot'), pages.C_TEXT, 1.2)
                except Exception as e:
                    canvas.draw_string(20, 200, t('快照加载失败', 'load failed') + f': {e}', pages.C_ALARM, 1.0)
            else:
                canvas.draw_string(20, 200, t('该记录无快照', 'No snapshot for this record'), pages.C_DIM, 1.2)
            pages.draw_back_btn(canvas)
            disp.show(canvas)
            continue

        if page == 'bind':
            bound, url_now = notifier.push_status()
            found = None
            if not bound:  # 已绑定=信息页，不再开摄像头扫码
                img = cam.read()
                for q in img.find_qrcodes():
                    u = q.payload()
                    if u.startswith(notifier.HOOK_PREFIX):
                        found = u
                        break
                if found:
                    notifier.save_webhook(found)
                    bound = True
                    threading.Thread(target=notifier.test_push, daemon=True).start()
                    bind_msg = t('识别成功，已绑定并推送测试消息', 'Bound & test sent')
            else:
                img = None
            _, url_now_show = notifier.push_status()
            canvas = image.Image(pages.W, pages.H, image.Format.FMT_RGB888)
            pages.draw_bind_page(canvas, img, bind_msg, found, bound, url_now_show)
            pages.draw_back_btn(canvas)
            disp.show(canvas)
            continue

        if page == 'settings':
            canvas = image.Image(pages.W, pages.H, image.Format.FMT_RGB888)
            content_h = pages.draw_settings_page(canvas, cfg_set, set_sel, set_dirty, set_offset)
            pages.draw_back_btn(canvas)
            tx2, ty2, pr2 = ts.read()[:3]

            if picker is not None:
                # ---- 滚轮弹窗 ----
                geo = pages.draw_value_picker(canvas, picker['name'], picker['values'],
                                              picker['idx'], picker['offset'])
                disp.show(canvas)
                if pr2:
                    if picker['drag_y'] is None:
                        picker['drag_y'] = ty2
                        picker['moved'] = 0
                    else:
                        dy = ty2 - picker['drag_y']
                        if abs(dy) >= 4:
                            picker['offset'] = max(0, min(picker['offset'] - dy,
                                           (len(picker['values']) - 1) * pages.PICK_ROW_H))
                            picker['drag_y'] = ty2
                            picker['moved'] += abs(dy)
                elif picker['drag_y'] is not None:
                    # 松手：吸附到最近值
                    if picker['moved'] < 8 and _in_rect(tx2, ty2, geo['ok']):
                        st.set_value(cfg_set, picker['key'], picker['values'][picker['idx']])
                        persist_settings()
                        picker = None
                    elif picker['moved'] < 8 and _in_rect(tx2, ty2, geo['cancel']):
                        picker = None
                    else:
                        picker['idx'] = min(len(picker['values']) - 1,
                                            picker['offset'] // pages.PICK_ROW_H)
                        picker['offset'] = picker['idx'] * pages.PICK_ROW_H
                        picker['drag_y'] = None
                continue

            disp.show(canvas)
            # ---- 列表滚动/点击 ----
            if pr2:
                if set_drag_y is None:
                    set_drag_y = ty2
                    set_drag_moved = 0
                else:
                    dy = ty2 - set_drag_y
                    if abs(dy) >= 5:
                        max_off = max(0, content_h - pages.H + 70)
                        set_offset = max(0, min(set_offset - dy, max_off))
                        set_drag_y = ty2
                        set_drag_moved += abs(dy)
            else:
                if set_drag_y is not None and set_drag_moved < 8:
                    # 视为点击
                    if _in_rect(tx2, ty2, pages.BACK_RECT):
                        page = 'monitor'  # 设置已即时保存
                    else:
                        # 命中行（考虑滚动偏移；普通条目/合并行统一处理）
                        hit = pages.settings_hit(tx2, ty2, set_offset)
                        if hit:
                            if hit['type'] == 'action' and hit['key'] == 'notify.bind':
                                page = 'bind'
                                bind_msg = t('请将飞书机器人二维码对准摄像头', 'point camera at QR')
                                set_sel = -1
                            elif hit['type'] == 'item':
                                key, values, name = hit['key'], hit['vals'], hit['name']
                                set_sel = hit['idx']
                                if values == [True, False]:
                                    st.set_value(cfg_set, key, not st.get(cfg_set, key))
                                    persist_settings()
                                else:
                                    cur = st.get(cfg_set, key)
                                    if cur not in values:  # 当前值不在网格则并入，保证滚轮定位到当前值
                                        values = sorted(set(values + [cur]))
                                    idx = values.index(cur)
                                    picker = {'key': key, 'name': name,
                                              'values': values, 'idx': idx,
                                              'offset': idx * pages.PICK_ROW_H,
                                              'drag_y': None, 'moved': 0}
                            elif hit['type'] == 'dual':
                                key, values, name = hit['key'], hit['vals'], hit['name']
                                cur = st.get(cfg_set, key)
                                if cur not in values:  # 当前值不在网格则并入，保证滚轮定位到当前值
                                    values = sorted(set(values + [cur]))
                                idx = values.index(cur)
                                picker = {'key': key, 'name': name,
                                          'values': values, 'idx': idx,
                                          'offset': idx * pages.PICK_ROW_H,
                                          'drag_y': None, 'moved': 0}
                set_drag_y = None
            continue

        if page != 'monitor':
            canvas = image.Image(pages.W, pages.H, image.Format.FMT_RGB888)
            if page == 'log':
                total = max(1, (len(log_rows) + 9) // 10)
                log_snap_rects = pages.draw_log_page(canvas, log_rows[log_page * 10: log_page * 10 + 10],
                                                     log_page, total, len(log_rows))
            else:
                # 摘要生成收尾：生成+语音合成都完成后才结束动画、上屏文本
                if summary_busy and summary_gen and summary_gen.get('done'):
                    if summary_gen['text']:
                        try:
                            synthesize_wav(summary_gen['text'])  # 动画保持，直到语音缓存就绪
                        except Exception as e:
                            print(f'[tts] 摘要语音合成失败: {type(e).__name__} {e}')
                    summary_busy = False
                    if summary_gen['text']:
                        import re
                        txt = summary_gen['text']
                        secs = re.findall(r'【([^】]+)】([^【]*)', txt)
                        summary_lines, spoken = [], []

                        def wrap_px(text, max_px=560, scale=0.95):
                            ls, cur, w = [], '', 0.0
                            for ch in text:
                                cw = (22 if ord(ch) > 0x2E80 else 12) * scale
                                if w + cw > max_px and cur:
                                    ls.append(cur)
                                    cur, w = '', 0.0
                                cur += ch
                                w += cw
                            if cur:
                                ls.append(cur)
                            return ls

                        for name, body in secs:
                            summary_lines.append(f'【{name}】')
                            body = body.strip()
                            spoken.append(f'{name}，{body}')
                            summary_lines += wrap_px(body)
                        summary_time = time.strftime('%m-%d %H:%M:%S')
                        pending_speak[0] = '。'.join(spoken)[:150]
                        pending_speak[1] = None
                    else:
                        summary_lines = [summary_gen.get('err', '') + ': ' + t('生成失败', 'failed'),
                                         t('（网络或服务不可用）', '(network unavailable)')]
                pages.draw_summary_page(canvas, t('巡检摘要', 'Inspection Summary'), summary_lines,
                                        busy=summary_busy, scope_label=_scope_label(),
                                        gen_time=summary_time, anim=int(time.time() * 2) % 3,
                                        tech_label=f'{map_client.text_model()} + VoxCPM2')
                if picker is not None and picker.get('ctx') == 'summary':
                    geo = pages.draw_value_picker(canvas, picker['name'], picker['values'],
                                                  picker['idx'], picker['offset'])
            pages.draw_back_btn(canvas)
            disp.show(canvas)
            if pending_speak[0]:  # 摘要帧已上屏，此时才合成+播放（失败则静默）
                speaker.speak_now(pending_speak[0], fallback=pending_speak[1])
                pending_speak = [None, None]
            if picker is not None and picker.get('ctx') == 'summary':
                tx2, ty2, pr2 = ts.read()[:3]
                if pr2:
                    if picker['drag_y'] is None:
                        picker['drag_y'] = ty2
                        picker['moved'] = 0
                    else:
                        dy = ty2 - picker['drag_y']
                        if abs(dy) >= 4:
                            picker['offset'] = max(0, min(picker['offset'] - dy,
                                           (len(picker['values']) - 1) * pages.PICK_ROW_H))
                            picker['drag_y'] = ty2
                            picker['moved'] += abs(dy)
                elif picker['drag_y'] is not None:
                    if picker['moved'] < 8 and _in_rect(tx2, ty2, geo['ok']):
                        summary_scope_idx = picker['idx']
                        picker = None
                        start_summary_gen()
                    elif picker['moved'] < 8 and _in_rect(tx2, ty2, geo['cancel']):
                        picker = None
                    else:
                        picker['idx'] = min(len(picker['values']) - 1,
                                            picker['offset'] // pages.PICK_ROW_H)
                        picker['offset'] = picker['idx'] * pages.PICK_ROW_H
                        picker['drag_y'] = None
            continue

        # 1) NPU 检测：隔帧执行（30fps 下 15Hz 足够跟踪），其余帧沿用上次结果
        speaker.prewarm_step(now)
        if frame_no % int(cfg_set['detect']['frame_skip']) == 1:
            objs = detector.detect(img, conf_th=float(cfg_set['detect']['conf_th']), iou_th=float(cfg_set['detect']['iou_th']))
            dets = [(o.class_id, (o.x, o.y, o.w, o.h))
                    for o in objs if o.class_id in fs_map]

        # 2) 跟踪匹配：跨类别 IoU（类别抖动不分裂跟踪），类别多数投票
        for tr in tracks:
            tr.seen = False
        for cls, box in dets:
            best, best_iou = None, 0.3
            for tr in tracks:
                if not tr.seen:
                    v = iou(tr.box, box)
                    if v > best_iou:
                        best, best_iou = tr, v
            if best is None:
                tr = MeterTrack(cls, box)
                low, high = thresholds_for(cfg_set, fs_map[cls])
                tr.checker = AlarmChecker(low, high, cfg_set['alarm']['event_interval'])
                tracks.append(tr)
            else:
                best.box = box
                best.seen = True
                best.last_seen = now
                best.vote(cls)
        removed = [t.id for t in tracks if now - t.last_seen >= LOST_SECONDS]
        tracks = [t for t in tracks if now - t.last_seen < LOST_SECONDS]
        if removed:
            pose_worker.drop(removed)

        # 2.5) MiniCPM-V 规格接管：跟踪稳定 2 秒后云端识别量程/单位（一次性，主线程）
        for tr in tracks:
            if not tr.spec_done and now - tr.created_at > 2.0:
                tr.spec_done = True
                if not cfg_set['pipeline']['cloud_spec']:
                    continue
                mb = int(cfg_set['detect']['min_box'])
                if tr.box[2] < mb or tr.box[3] < mb:  # 太小的杂项框不值得云端识别
                    continue
                try:
                    x, y, w, h = tr.box
                    crop = even_crop(img, x, y, w, h)
                    if crop is None:
                        raise ValueError('crop too small')
                    spec = map_client.recognize_meter_spec(crop.to_jpeg().to_bytes())
                    fs_raw = float(spec['max_scale'])
                    cands = sorted(set(fs_map.values()))  # 合法量程: 1.6 / 10 / 25
                    fs = min(cands, key=lambda c: abs(c - fs_raw))
                    if abs(fs - fs_raw) / fs > 0.40:  # 偏差过大视为误读，回退本地类别
                        print(f'[MiniCPM-V] 表#{tr.id} 识别 {fs_raw} 偏离三种规格过远，忽略')
                    else:
                        tr.cloud_spec = {'full_scale': fs, 'unit': 'MPa',
                                         'name': spec.get('type', '压力表'),
                                         'condition': spec.get('condition', '')}
                        print(f'[MiniCPM-V] 表#{tr.id} 识别: {fs:g}MPa (原始 {fs_raw}) 状态 {tr.cloud_spec["condition"]}')
                except Exception as e:
                    print(f'[MiniCPM-V] 表#{tr.id} 识别失败: {type(e).__name__} {str(e)[-140:]}')

        # 3) 关键点：检测帧立即把 ROI 投给后台 pose 线程（不阻塞显示）
        for tr in tracks:
            x, y, w, h = tr.box
            crop = even_crop(img, x, y, w, h)
            if crop is not None:
                arr = np.frombuffer(crop.to_bytes(), np.uint8).reshape(crop.height(), crop.width(), 3)
                pose_worker.submit(tr, arr, int(x) & ~1, int(y) & ~1, w, h)

        # 4) 预警判定 + 日志 + TTS/推送/截图
        global_level = NORMAL
        for tr in tracks:
            if tr.reading is None:
                continue
            eff_fs, eff_unit, eff_label = spec_of(tr, specs, fs_map)
            # 阈值随有效规格/设置自动同步（云端接管、设置修改均生效）
            low, high = thresholds_for(cfg_set, eff_fs)
            if (tr.checker.low, tr.checker.high) != (low, high):
                tr.checker.low, tr.checker.high = low, high
            level, event = tr.checker.update(tr.reading, eff_fs)
            global_level = max(global_level, level)
            if event:
                # 标签稳定性门槛：本地类别投票未收敛（抖动期）时抑制误报
                if tr.cloud_spec is None:
                    votes = tr.cls_votes
                    maj = max(set(votes), key=votes.count)
                    if len(votes) < 8 or votes.count(maj) / len(votes) < 0.7:
                        continue
                msg = f'[{eff_label}] 读数 {tr.reading} {eff_unit}'
                print(f'[预警] 表#{tr.id} {msg} -> {LEVEL_NAME[level]}')
                snap_path = notifier.alert_path(tr.id, LEVEL_NAME[level], tr.reading)
                logger.log(tr.id, eff_label, eff_fs, tr.reading, LEVEL_NAME[level], snapshot=snap_path)
                # 语音播报：挂起待播，本帧先上屏新读数，随后主线程合成+播放
                if cfg_set['alarm']['tts_enabled']:
                    action = '超过' if level == HIGH else '低于'
                    speak_label = eff_label.replace('(AI)', '')  # 屏幕标记不进语音
                    pending_speak[0] = f'注意，{speak_label}仪表读数{tr.reading:g}{eff_unit}，'                                        f'{action}安全阈值，请立即检查'
                    pending_speak[1] = PRESET_HIGH if level == HIGH else PRESET_LOW
                # 飞书推送（异步）
                thr_val = low if level == LOW else high
                threading.Thread(target=notifier.push_alarm,
                                 args=(level, eff_label, tr.reading, eff_unit, thr_val),
                                 daemon=True).start()
                # 告警截图
                img.save(snap_path)

        # 5) 监控 HUD 页面
        pipeline = 'MiniCPM-V+POSE' if any(t.cloud_spec for t in tracks) else 'YOLO+POSE'
        if page == 'monitor':
            for tr in tracks:
                eff_fs, eff_unit, eff_label = spec_of(tr, specs, fs_map)
                level = tr.checker.state if tr.checker else NORMAL
                overlay.draw_meter(img, tr.box, level,
                                   tr.reading if tr.reading is not None else None,
                                   eff_unit, tr.kpts,
                                   spec=eff_label)
            pages.draw_top_bar(img, global_level, pipeline)
            pages.draw_buttons(img)
            if DEMO:
                recorder.add_ui(img)
                if recorder.done():
                    recorder.finalize()
                    break
            # 调试帧（全分辨率带叠加）
            if tracks and int(now) % 5 == 0 and int(now) != getattr(main, '_last_dbg', 0):
                main._last_dbg = int(now)
                img.save('/root/gaugesense/tools/debug_live.jpg')
            disp.show(img)
            if pending_speak[0]:  # 新读数帧已上屏，此时才合成+播放
                speaker.speak_now(pending_speak[0], fallback=pending_speak[1])
                pending_speak = [None, None]
            continue  # 记录/摘要页不跑视觉链路

    logger.close()
    if DEMO:
        recorder.finalize()
    print('应用退出')


if __name__ == '__main__':
    main()
