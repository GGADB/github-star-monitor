import sys
import time
import threading
from PySide6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QTableWidget, QTableWidgetItem, QPushButton, QLineEdit, QLabel,
    QSpinBox, QGroupBox, QFormLayout, QMessageBox, QHeaderView,
    QTextEdit, QSplitter, QAbstractItemView, QDialog, QDialogButtonBox,
    QTabWidget, QComboBox, QProgressBar
)
from PySide6.QtCore import Qt, QTimer, Signal, QObject, QUrl
from PySide6.QtGui import QColor, QFont, QDesktopServices

import config as cfg
import db
import monitor
import github_api
import trending_api
from i18n import translate_cached


class WorkerSignals(QObject):
    finished = Signal(list, list)
    error = Signal(str)


class TrendingSignals(QObject):
    finished = Signal(list, str, str)
    error = Signal(str)


class TranslateSignals(QObject):
    done = Signal(int, str)


class PollWorker(threading.Thread):
    def __init__(self, app_config):
        super().__init__(daemon=True)
        self.app_config = app_config
        self.signals = WorkerSignals()

    def run(self):
        try:
            conn = db.get_conn()
            results, alerts = monitor.poll_all_repos(self.app_config, conn)
            conn.close()
            self.signals.finished.emit(results, alerts)
        except Exception as e:
            self.signals.error.emit(str(e))


class FetchTrendingWorker(threading.Thread):
    def __init__(self, period, language):
        super().__init__(daemon=True)
        self.period = period
        self.language = language
        self.signals = TrendingSignals()

    def run(self):
        try:
            repos = trending_api.fetch_trending(
                language=self.language, since=self.period
            )
            self.signals.finished.emit(repos, self.period, self.language)
        except Exception as e:
            self.signals.error.emit(str(e))


class TranslateWorker(threading.Thread):
    def __init__(self, row, text):
        super().__init__(daemon=True)
        self.row = row
        self.text = text
        self.signals = TranslateSignals()

    def run(self):
        try:
            result = translate_cached(self.text)
            self.signals.done.emit(self.row, result)
        except Exception:
            self.signals.done.emit(self.row, self.text)


class AddRepoDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("添加仓库")
        self.setMinimumWidth(400)
        layout = QFormLayout(self)
        self.repo_input = QLineEdit()
        self.repo_input.setPlaceholderText("例如: colbymchenry/codegraph")
        layout.addRow("仓库名:", self.repo_input)
        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addRow(buttons)

    def get_repo(self) -> str:
        return self.repo_input.text().strip()


PERIOD_MAP = {"今日": "daily", "本周": "weekly", "本月": "monthly"}
PERIOD_CN = {"since_last": "距上次", "daily": "日", "weekly": "周", "monthly": "月"}
# Trending 最低涨 star 阈值
TRENDING_THRESHOLDS = {"daily": 50, "weekly": 1500, "monthly": 3000}

CATEGORY_COLORS = {
    "AI/LLM": "#9b59b6",
    "Web/前端": "#3498db",
    "后端/基础设施": "#2ecc71",
    "区块链/Web3": "#f39c12",
    "移动开发": "#1abc9c",
    "游戏开发": "#e74c3c",
    "安全": "#c0392b",
    "数据/分析": "#2980b9",
    "开发者工具": "#7f8c8d",
    "文档/知识管理": "#d35400",
    "多媒体": "#8e44ad",
    "自动化/RPA": "#16a085",
    "其他": "#95a5a6",
}


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("GitHub Star 工具箱")
        self.setMinimumSize(1200, 720)

        self.app_config = cfg.load_config()
        self.alerts: list = []
        self._polling = False
        self._fetching = False
        self._current_trending = []
        self._translate_workers = []

        # 启动时清理 90 天前的旧记录
        cleanup_conn = db.get_conn()
        db.cleanup_old_records(cleanup_conn, days=90)
        cleanup_conn.close()

        self._init_ui()
        self._init_timer()

    def _init_ui(self):
        central = QWidget()
        self.setCentralWidget(central)
        main_layout = QVBoxLayout(central)

        self.tabs = QTabWidget()
        main_layout.addWidget(self.tabs)

        self._build_trending_tab()
        self._build_monitor_tab()
        self._build_alert_tab()

        self.statusBar().showMessage("就绪")

    # ── Trending 排行榜 ──

    def _build_trending_tab(self):
        tab = QWidget()
        layout = QVBoxLayout(tab)

        top_bar = QHBoxLayout()
        top_bar.addWidget(QLabel("时间:"))
        self.trend_period = QComboBox()
        self.trend_period.addItems(PERIOD_MAP.keys())
        self.trend_period.currentTextChanged.connect(self._fetch_trending)
        top_bar.addWidget(self.trend_period)

        top_bar.addWidget(QLabel("语言:"))
        self.trend_lang = QComboBox()
        self.trend_lang.addItem("全部", "")
        self.trend_lang.setMinimumWidth(150)
        self.trend_lang.currentTextChanged.connect(self._fetch_trending)
        top_bar.addWidget(self.trend_lang)

        top_bar.addWidget(QLabel("分类:"))
        self.trend_cat = QComboBox()
        self.trend_cat.addItem("全部", "")
        for cat in CATEGORY_COLORS:
            self.trend_cat.addItem(cat, cat)
        self.trend_cat.setMinimumWidth(120)
        self.trend_cat.currentTextChanged.connect(self._apply_trending_filter)
        top_bar.addWidget(self.trend_cat)

        top_bar.addWidget(QLabel("排序:"))
        self.trend_sort = QComboBox()
        self.trend_sort.addItem("涨 Star ↓", "delta_desc")
        self.trend_sort.addItem("涨 Star ↑", "delta_asc")
        self.trend_sort.addItem("总 Star ↓", "stars_desc")
        self.trend_sort.addItem("总 Star ↑", "stars_asc")
        self.trend_sort.addItem("排名", "rank")
        self.trend_sort.setMinimumWidth(110)
        self.trend_sort.currentTextChanged.connect(self._apply_trending_filter)
        top_bar.addWidget(self.trend_sort)

        self.trend_refresh = QPushButton("刷新")
        self.trend_refresh.clicked.connect(self._fetch_trending)
        top_bar.addWidget(self.trend_refresh)
        top_bar.addStretch()

        self.trend_status = QLabel("就绪")
        top_bar.addWidget(self.trend_status)
        layout.addLayout(top_bar)

        self.trend_progress = QProgressBar()
        self.trend_progress.setRange(0, 0)
        self.trend_progress.setVisible(False)
        layout.addWidget(self.trend_progress)

        btn_row = QHBoxLayout()
        self.add_to_monitor_btn = QPushButton("添加选中到关注列表")
        self.add_to_monitor_btn.clicked.connect(self._add_selected_to_monitor)
        self.add_to_monitor_btn.setStyleSheet(
            "QPushButton { background-color: #27ae60; color: white; font-weight: bold; padding: 6px 16px; }"
        )
        btn_row.addWidget(self.add_to_monitor_btn)
        btn_row.addStretch()
        layout.addLayout(btn_row)

        self.trend_table = QTableWidget()
        self.trend_table.setColumnCount(8)
        self.trend_table.setHorizontalHeaderLabels([
            "排名", "仓库", "描述(中文)", "分类", "语言", "总 Star", "涨 Star", "链接"
        ])
        h = self.trend_table.horizontalHeader()
        h.setSectionResizeMode(0, QHeaderView.ResizeToContents)
        h.setSectionResizeMode(1, QHeaderView.ResizeToContents)
        h.setSectionResizeMode(2, QHeaderView.Stretch)
        h.setSectionResizeMode(3, QHeaderView.ResizeToContents)
        h.setSectionResizeMode(4, QHeaderView.ResizeToContents)
        h.setSectionResizeMode(5, QHeaderView.ResizeToContents)
        h.setSectionResizeMode(6, QHeaderView.ResizeToContents)
        h.setSectionResizeMode(7, QHeaderView.ResizeToContents)
        self.trend_table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.trend_table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.trend_table.setAlternatingRowColors(True)
        self.trend_table.setWordWrap(True)
        self.trend_table.verticalHeader().setSectionResizeMode(QHeaderView.ResizeToContents)
        self.trend_table.cellDoubleClicked.connect(self._open_trending_url)
        layout.addWidget(self.trend_table)

        self.tabs.addTab(tab, "Trending 排行榜")
        QTimer.singleShot(500, self._load_trending_langs)

    def _load_trending_langs(self):
        langs = trending_api.get_available_languages()
        for lang in langs:
            self.trend_lang.addItem(lang["name"], lang["urlParam"])
        QTimer.singleShot(300, self._fetch_trending)

    # ── 仓库监控 ──

    def _build_monitor_tab(self):
        tab = QWidget()
        layout = QVBoxLayout(tab)

        btn_row = QHBoxLayout()
        self.add_btn = QPushButton("添加仓库")
        self.add_btn.clicked.connect(self._add_repo)
        self.remove_btn = QPushButton("移除选中")
        self.remove_btn.clicked.connect(self._remove_repo)
        self.poll_btn = QPushButton("立即检查")
        self.poll_btn.clicked.connect(self._poll_now)
        btn_row.addWidget(self.add_btn)
        btn_row.addWidget(self.remove_btn)
        btn_row.addWidget(self.poll_btn)
        btn_row.addStretch()
        layout.addLayout(btn_row)

        self.monitor_table = QTableWidget()
        self.monitor_table.setColumnCount(9)
        self.monitor_table.setHorizontalHeaderLabels([
            "仓库", "Star 数", "距上次", "日增", "周增", "月增", "语言", "分类", "描述"
        ])
        self.monitor_table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.monitor_table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.monitor_table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.monitor_table.setAlternatingRowColors(True)
        layout.addWidget(self.monitor_table)
        self.tabs.addTab(tab, "仓库监控")

    # ── 暴涨预警 ──

    def _build_alert_tab(self):
        tab = QWidget()
        layout = QVBoxLayout(tab)

        config_group = QGroupBox("预警设置")
        config_lay = QHBoxLayout(config_group)

        form1 = QFormLayout()
        self.token_input = QLineEdit()
        self.token_input.setPlaceholderText("可选，提升 API 限额")
        self.token_input.setEchoMode(QLineEdit.Password)
        self.token_input.setText(self.app_config.get("github_token", ""))
        form1.addRow("GitHub Token:", self.token_input)

        self.interval_spin = QSpinBox()
        self.interval_spin.setRange(1, 1440)
        self.interval_spin.setValue(self.app_config.get("poll_interval_minutes", 60))
        self.interval_spin.setSuffix(" 分钟")
        form1.addRow("轮询间隔:", self.interval_spin)
        config_lay.addLayout(form1)

        form2 = QFormLayout()
        self.daily_spin = QSpinBox()
        self.daily_spin.setRange(1, 100000)
        self.daily_spin.setValue(self.app_config.get("thresholds", {}).get("daily", 50))
        form2.addRow("距上次阈值:", self.daily_spin)

        self.weekly_spin = QSpinBox()
        self.weekly_spin.setRange(1, 100000)
        self.weekly_spin.setValue(self.app_config.get("thresholds", {}).get("weekly", 200))
        form2.addRow("周增阈值:", self.weekly_spin)

        self.monthly_spin = QSpinBox()
        self.monthly_spin.setRange(1, 100000)
        self.monthly_spin.setValue(self.app_config.get("thresholds", {}).get("monthly", 500))
        form2.addRow("月增阈值:", self.monthly_spin)
        config_lay.addLayout(form2)

        save_btn = QPushButton("保存设置")
        save_btn.clicked.connect(self._save_settings)
        config_lay.addWidget(save_btn)
        layout.addWidget(config_group)

        top_bar = QHBoxLayout()
        clear_btn = QPushButton("清空预警")
        clear_btn.clicked.connect(lambda: self.alert_text.clear())
        top_bar.addWidget(clear_btn)
        top_bar.addStretch()
        self.alert_count_label = QLabel("共 0 条预警")
        top_bar.addWidget(self.alert_count_label)
        layout.addLayout(top_bar)

        self.alert_text = QTextEdit()
        self.alert_text.setReadOnly(True)
        self.alert_text.setStyleSheet("QTextEdit { font-size: 14px; }")
        layout.addWidget(self.alert_text)

        self.tabs.addTab(tab, "暴涨预警")

    # ── Timer ──

    def _init_timer(self):
        self.timer = QTimer(self)
        self.timer.timeout.connect(self._poll_now)
        interval_ms = self.app_config.get("poll_interval_minutes", 30) * 60 * 1000
        self.timer.start(interval_ms)
        QTimer.singleShot(3000, self._poll_now)

    # ── 监控操作 ──

    def _refresh_monitor_table(self):
        repos = self.app_config.get("repos", [])
        self.monitor_table.setRowCount(len(repos))
        for i, repo in enumerate(repos):
            self.monitor_table.setItem(i, 0, QTableWidgetItem(repo))
            self.monitor_table.setItem(i, 1, QTableWidgetItem("-"))
            for c in range(2, 9):
                self.monitor_table.setItem(i, c, QTableWidgetItem("-"))

    def _add_repo(self):
        dlg = AddRepoDialog(self)
        if dlg.exec() == QDialog.Accepted:
            repo = dlg.get_repo()
            if not repo:
                return
            if "/" not in repo:
                QMessageBox.warning(self, "格式错误", "请输入 owner/repo 格式")
                return
            repos = self.app_config.get("repos", [])
            if repo in repos:
                QMessageBox.information(self, "提示", "该仓库已在列表中")
                return
            repos.append(repo)
            self.app_config["repos"] = repos
            cfg.save_config(self.app_config)
            self._refresh_monitor_table()

    def _remove_repo(self):
        row = self.monitor_table.currentRow()
        if row < 0:
            return
        repo = self.app_config["repos"][row]
        reply = QMessageBox.question(self, "确认", f"确定移除 {repo}？")
        if reply == QMessageBox.Yes:
            self.app_config["repos"].pop(row)
            cfg.save_config(self.app_config)
            self._refresh_monitor_table()

    def _save_settings(self):
        self.app_config["github_token"] = self.token_input.text().strip()
        self.app_config["poll_interval_minutes"] = self.interval_spin.value()
        self.app_config.setdefault("thresholds", {})
        self.app_config["thresholds"]["daily"] = self.daily_spin.value()
        self.app_config["thresholds"]["weekly"] = self.weekly_spin.value()
        self.app_config["thresholds"]["monthly"] = self.monthly_spin.value()
        cfg.save_config(self.app_config)
        self.timer.stop()
        self.timer.start(self.interval_spin.value() * 60 * 1000)
        self.statusBar().showMessage("设置已保存")

    def _poll_now(self):
        if self._polling or not self.app_config.get("repos"):
            return
        self._polling = True
        self.poll_btn.setEnabled(False)
        self.statusBar().showMessage("正在检查仓库...")
        self.worker = PollWorker(self.app_config)
        self.worker.signals.finished.connect(self._on_poll_done)
        self.worker.signals.error.connect(self._on_poll_error)
        self.worker.start()

    def _on_poll_done(self, results, alerts):
        self._polling = False
        self.poll_btn.setEnabled(True)
        for i, r in enumerate(results):
            if i >= self.monitor_table.rowCount():
                break
            if r.get("error"):
                self.monitor_table.setItem(i, 1, QTableWidgetItem("错误"))
                self.monitor_table.setItem(i, 8, QTableWidgetItem(r["error"]))
                continue
            self.monitor_table.setItem(i, 1, QTableWidgetItem(f"{r['stars']:,}"))

            # 距上次
            dl = r.get("delta_last", 0)
            last_item = QTableWidgetItem(f"+{dl}" if dl else "-")
            if dl > 0:
                last_item.setForeground(QColor("#e74c3c"))
            self.monitor_table.setItem(i, 2, last_item)

            for col, key, color in [(3, "delta_day", "#e74c3c"), (4, "delta_week", "#e67e22"), (5, "delta_month", "#27ae60")]:
                item = QTableWidgetItem(f"+{r[key]}")
                if r[key] > 0:
                    item.setForeground(QColor(color))
                self.monitor_table.setItem(i, col, item)
            self.monitor_table.setItem(i, 6, QTableWidgetItem(r.get("language", "")))
            self.monitor_table.setItem(i, 7, QTableWidgetItem(r.get("category", "其他")))
            self.monitor_table.setItem(i, 8, QTableWidgetItem(r.get("description", "")[:60]))

        for alert in alerts:
            self.alerts.append(alert)
            ts = time.strftime("%H:%M:%S", time.localtime())
            self.alert_text.append(
                f"[{ts}] {alert.repo} {PERIOD_CN.get(alert.period, alert.period)}"
                f"增长 +{alert.delta} star ({alert.old_stars} -> {alert.new_stars})，超阈值 {alert.threshold}！"
            )
            self.alert_count_label.setText(f"共 {len(self.alerts)} 条预警")

        rate = github_api.check_rate_limit(self.app_config.get("github_token", ""))
        self.statusBar().showMessage(f"检查完成 | API 剩余: {rate['remaining']}/{rate['limit']}")

    def _on_poll_error(self, msg):
        self._polling = False
        self.poll_btn.setEnabled(True)
        self.statusBar().showMessage(f"检查失败: {msg}")

    # ── Trending 操作 ──

    def _fetch_trending(self):
        if self._fetching:
            return
        self._fetching = True
        self.trend_refresh.setEnabled(False)
        self.trend_progress.setVisible(True)
        self.trend_status.setText("正在获取...")
        period = PERIOD_MAP.get(self.trend_period.currentText(), "daily")
        language = self.trend_lang.currentData() or ""
        self.trend_worker = FetchTrendingWorker(period, language)
        self.trend_worker.signals.finished.connect(self._on_trending_done)
        self.trend_worker.signals.error.connect(self._on_trending_error)
        self.trend_worker.start()

    def _on_trending_done(self, repos, period, language):
        self._fetching = False
        self.trend_refresh.setEnabled(True)
        self.trend_progress.setVisible(False)
        self._current_trending = repos
        period_reverse = {v: k for k, v in PERIOD_MAP.items()}
        lt = f" ({language})" if language else ""
        self.trend_status.setText(f"{period_reverse.get(period, period)}{lt} - {len(repos)} 个仓库")
        self._apply_trending_filter()

    def _apply_trending_filter(self):
        if not self._current_trending:
            return

        # 按涨 star 阈值过滤
        period = PERIOD_MAP.get(self.trend_period.currentText(), "daily")
        threshold = TRENDING_THRESHOLDS.get(period, 0)
        filtered = [r for r in self._current_trending if r.current_period_stars >= threshold]

        # 按分类过滤
        cat = self.trend_cat.currentData() or ""
        if cat:
            filtered = [r for r in filtered if r.category == cat]

        # 排序
        sort_key = self.trend_sort.currentData() or "delta_desc"
        if sort_key == "delta_desc":
            filtered.sort(key=lambda r: r.current_period_stars, reverse=True)
        elif sort_key == "delta_asc":
            filtered.sort(key=lambda r: r.current_period_stars, reverse=False)
        elif sort_key == "stars_desc":
            filtered.sort(key=lambda r: r.stars, reverse=True)
        elif sort_key == "stars_asc":
            filtered.sort(key=lambda r: r.stars, reverse=False)
        # "rank" 保持原始顺序

        self._populate_trending(filtered)
        status = f"阈值: +{threshold} | "
        if cat:
            status += f"分类: {cat} | "
        status += f"{len(filtered)} 个仓库"
        self.trend_status.setText(status)

    def _on_trending_error(self, msg):
        self._fetching = False
        self.trend_refresh.setEnabled(True)
        self.trend_progress.setVisible(False)
        self.trend_status.setText(f"获取失败: {msg}")

    def _populate_trending(self, repos):
        self.trend_table.setRowCount(len(repos))
        colors = [QColor("#FFD700"), QColor("#C0C0C0"), QColor("#CD7F32")]

        for i, repo in enumerate(repos):
            rank = QTableWidgetItem(str(i + 1))
            rank.setTextAlignment(Qt.AlignCenter)
            if i < 3:
                rank.setFont(QFont("", -1, QFont.Bold))
                rank.setForeground(colors[i])
            self.trend_table.setItem(i, 0, rank)
            self.trend_table.setItem(i, 1, QTableWidgetItem(f"{repo.author}/{repo.name}"))

            cn_desc = repo.description_cn if repo.description_cn else "翻译中..."
            desc_item = QTableWidgetItem(cn_desc)
            # 悬停显示英文原文
            tooltip = f"原文: {repo.description}" if repo.description else ""
            desc_item.setToolTip(tooltip)
            self.trend_table.setItem(i, 2, desc_item)

            cat = repo.category or "其他"
            cat_item = QTableWidgetItem(cat)
            cat_color = CATEGORY_COLORS.get(cat, "#95a5a6")
            cat_item.setForeground(QColor(cat_color))
            cat_item.setFont(QFont("", -1, QFont.Bold))
            self.trend_table.setItem(i, 3, cat_item)

            lang_item = QTableWidgetItem(repo.language)
            if repo.language_color:
                lang_item.setForeground(QColor(repo.language_color))
            self.trend_table.setItem(i, 4, lang_item)

            s = QTableWidgetItem(f"{repo.stars:,}")
            s.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
            self.trend_table.setItem(i, 5, s)

            d = QTableWidgetItem(f"+{repo.current_period_stars:,}")
            d.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
            d.setForeground(QColor("#e74c3c"))
            d.setFont(QFont("", -1, QFont.Bold))
            self.trend_table.setItem(i, 6, d)

            link = QTableWidgetItem("打开")
            link.setForeground(QColor("#3498db"))
            link.setData(Qt.UserRole, repo.url)
            self.trend_table.setItem(i, 7, link)

        self._start_translations(repos)

    def _start_translations(self, repos):
        self._translate_workers.clear()
        for i, repo in enumerate(repos):
            if repo.description:
                worker = TranslateWorker(i, repo.description)
                worker.signals.done.connect(self._on_translate_done)
                self._translate_workers.append(worker)
                worker.start()

    def _on_translate_done(self, row, text):
        if row < self.trend_table.rowCount():
            item = self.trend_table.item(row, 2)
            if item and item.text() == "翻译中...":
                new_item = QTableWidgetItem(text)
                if row < len(self._current_trending):
                    orig = self._current_trending[row].description
                    new_item.setToolTip(f"原文: {orig}" if orig else "")
                self.trend_table.setItem(row, 2, new_item)
            if row < len(self._current_trending):
                self._current_trending[row].description_cn = text

    def _open_trending_url(self, row, col):
        url = None
        if col in (1, 7):
            item = self.trend_table.item(row, 7)
            if item:
                url = item.data(Qt.UserRole)
        if not url and row < len(self._current_trending):
            url = self._current_trending[row].url
        if url:
            QDesktopServices.openUrl(QUrl(url))

    def _add_selected_to_monitor(self):
        row = self.trend_table.currentRow()
        if row < 0 or row >= len(self._current_trending):
            QMessageBox.information(self, "提示", "请先在排行榜中选中一行")
            return

        repo = self._current_trending[row]
        repo_name = f"{repo.author}/{repo.name}"
        repos = self.app_config.get("repos", [])

        if repo_name in repos:
            QMessageBox.information(self, "提示", f"{repo_name} 已在关注列表中")
            return

        repos.append(repo_name)
        self.app_config["repos"] = repos
        cfg.save_config(self.app_config)
        self._refresh_monitor_table()
        self.statusBar().showMessage(f"已添加到关注列表: {repo_name}")
        QMessageBox.information(self, "成功", f"已添加 {repo_name} 到关注列表\n\n可在「仓库监控」标签页查看")
