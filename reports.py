# -*- coding: utf-8 -*-
"""
Генерация PDF-отчётов для «Легенды Пармы».

Структура повторяет пример из reference-проекта:
  - PDFReporter: базовый класс (шрифты, стили)
  - StatisticalReport: статистика с графиками и таблицами
  - DetailedReport: детальный отчёт по маршрутам/турам

Стилистика: зелёный акцент (#2ecc71) + читаемый тёмный текст на светлом фоне.

Использование:
    python reports.py statistical
    python reports.py detailed --type routes
    python reports.py detailed --type tours
"""
import os
import sys
import io
import logging
from datetime import datetime, timedelta
from pathlib import Path

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')

from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm, inch
from reportlab.lib.colors import HexColor
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle,
    PageBreak, Image, KeepTogether
)
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib import colors
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

# ─── Подключение к БД ───
PROJECT_ROOT = Path(__file__).parent
sys.path.insert(0, str(PROJECT_ROOT))

from dotenv import load_dotenv
load_dotenv(PROJECT_ROOT / '.env')

import mysql.connector

DB_CONFIG = {
    'host': os.getenv('LP_DB_HOST', '127.0.0.1'),
    'port': int(os.getenv('LP_DB_PORT', '3306')),
    'database': os.getenv('LP_DB_NAME', 'legends_parma'),
    'user': os.getenv('LP_DB_USER', 'root'),
    'password': os.getenv('LP_DB_PASSWORD', ''),
    'use_pure': True,
}


# ─── Цвета: акцент приложения + читаемые текстовые цвета ───
ACCENT     = HexColor('#2ecc71')
ACCENT2    = HexColor('#3498db')
ACCENT3    = HexColor('#9b59b6')
ACCENT4    = HexColor('#e67e22')
ACCENT5    = HexColor('#1abc9c')
ACCENT6    = HexColor('#e74c3c')
TEXT_DARK  = HexColor('#1e1e2e')
TEXT_DIM   = HexColor('#555555')
BG_WHITE   = HexColor('#ffffff')
BG_LIGHT   = HexColor('#f8faf8')
BG_CARD    = HexColor('#f0f4f0')
TABLE_HEAD = HexColor('#2ecc71')
TABLE_HEAD_TEXT = HexColor('#ffffff')
TABLE_ROW1 = HexColor('#f0f4f0')
TABLE_ROW2 = HexColor('#ffffff')
BORDER_CLR = HexColor('#dddddd')
CHART_COLORS = ['#2ecc71', '#3498db', '#9b59b6', '#e67e22', '#1abc9c', '#e74c3c', '#f1c40f', '#e91e63']


# ═══════════════════════════════════════════════════════════
#  БАЗОВЫЙ КЛАСС
# ═══════════════════════════════════════════════════════════
class PDFReporter:
    """Базовый класс для генерации PDF-отчётов."""

    def __init__(self):
        self.cyrillic_font = self.setup_fonts()
        self.styles = getSampleStyleSheet()
        self.setup_styles()

    def setup_fonts(self):
        """Регистрация кириллических шрифтов."""
        font_paths = [
            'C:/Windows/Fonts/arial.ttf',
            'C:/Windows/Fonts/ARIAL.TTF',
            '/usr/share/fonts/truetype/freefont/FreeSans.ttf',
            '/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf',
            '/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',
            '/Library/Fonts/Arial.ttf',
            '/System/Library/Fonts/Arial.ttf',
        ]
        for fp in font_paths:
            if os.path.exists(fp):
                try:
                    pdfmetrics.registerFont(TTFont('Cyrillic', fp))
                    pdfmetrics.registerFont(TTFont('Cyrillic-Bold', fp))
                    logging.info(f"Шрифт: {fp}")
                    return 'Cyrillic'
                except Exception as e:
                    logging.warning(f"Не удалось зарегистрировать {fp}: {e}")
        logging.warning("Кириллические шрифты не найдены, используется Helvetica")
        return 'Helvetica'

    def setup_styles(self):
        """Настройка стилей параграфов."""
        font = self.cyrillic_font

        self.title_style = ParagraphStyle(
            'AppTitle', parent=self.styles['Title'],
            fontName=f'{font}-Bold', fontSize=20,
            textColor=TEXT_DARK, spaceAfter=10 * mm,
            alignment=1,
        )
        self.subtitle_style = ParagraphStyle(
            'AppSubtitle', parent=self.styles['Normal'],
            fontName=font, fontSize=13,
            textColor=TEXT_DIM, spaceAfter=8 * mm,
            alignment=1,
        )
        self.heading_style = ParagraphStyle(
            'AppHeading', parent=self.styles['Heading2'],
            fontName=f'{font}-Bold', fontSize=14,
            textColor=TEXT_DARK, spaceAfter=5 * mm, spaceBefore=6 * mm,
            borderColor=ACCENT, borderWidth=0, borderPadding=0,
        )
        self.normal_style = ParagraphStyle(
            'AppNormal', parent=self.styles['Normal'],
            fontName=font, fontSize=10,
            textColor=TEXT_DARK, leading=13, spaceAfter=3 * mm,
        )
        self.small_style = ParagraphStyle(
            'AppSmall', parent=self.styles['Normal'],
            fontName=font, fontSize=8,
            textColor=TEXT_DIM, leading=10,
        )
        self.table_header_style = ParagraphStyle(
            'TableHeader', parent=self.styles['Normal'],
            fontName=f'{font}-Bold', fontSize=9,
            textColor=TABLE_HEAD_TEXT, alignment=1,
        )
        self.table_cell_style = ParagraphStyle(
            'TableCell', parent=self.styles['Normal'],
            fontName=font, fontSize=8,
            textColor=TEXT_DARK, leading=10,
        )
        self.table_cell_center = ParagraphStyle(
            'TableCellCenter', parent=self.table_cell_style,
            alignment=1,
        )

    def make_table_style(self, rows_count):
        """Базовый стиль таблицы."""
        cmds = [
            ('FONTNAME', (0, 0), (-1, 0), f'{self.cyrillic_font}-Bold'),
            ('FONTSIZE', (0, 0), (-1, -1), 8),
            ('TEXTCOLOR', (0, 0), (-1, 0), TABLE_HEAD_TEXT),
            ('BACKGROUND', (0, 0), (-1, 0), TABLE_HEAD),
            ('TEXTCOLOR', (0, 1), (-1, -1), TEXT_DARK),
            ('ALIGN', (0, 0), (-1, 0), 'CENTER'),
            ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
            ('BOX', (0, 0), (-1, -1), 0.5, BORDER_CLR),
            ('INNERGRID', (0, 0), (-1, -1), 0.3, BORDER_CLR),
            ('TOPPADDING', (0, 0), (-1, -1), 5),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 5),
            ('LEFTPADDING', (0, 0), (-1, -1), 4),
            ('RIGHTPADDING', (0, 0), (-1, -1), 4),
        ]
        for i in range(1, rows_count):
            bg = TABLE_ROW1 if i % 2 == 1 else TABLE_ROW2
            cmds.append(('BACKGROUND', (0, i), (-1, i), bg))
        return TableStyle(cmds)


# ═══════════════════════════════════════════════════════════
#  ГЕНЕРАЦИЯ ГРАФИКОВ
# ═══════════════════════════════════════════════════════════
def generate_chart_image(chart_type='bar', labels=None, data=None, title=''):
    """Создать график и вернуть BytesIO с PNG."""
    if not labels or not data:
        return None

    fig, ax = plt.subplots(figsize=(7, 4), dpi=130)
    fig.patch.set_facecolor('#ffffff')
    ax.set_facecolor('#f8f8f8')

    chart_colors = CHART_COLORS[:len(data)]

    if chart_type == 'bar':
        bars = ax.bar(labels, data, color=chart_colors, edgecolor='#ffffff', linewidth=0.5, zorder=3)
        for bar, val in zip(bars, data):
            ax.text(bar.get_x() + bar.get_width() / 2, bar.get_height() + max(data) * 0.02,
                    str(val), ha='center', va='bottom', color='#1e1e2e', fontsize=9, fontweight='bold')
        ax.set_ylabel('Количество', color='#555555', fontsize=9)
        ax.tick_params(colors='#666666', labelsize=8)
        ax.tick_params(axis='x', rotation=30)
        ax.spines['bottom'].set_color('#cccccc')
        ax.spines['left'].set_color('#cccccc')
        ax.spines['top'].set_visible(False)
        ax.spines['right'].set_visible(False)
        ax.set_axisbelow(True)
        ax.grid(axis='y', alpha=0.3, color='#cccccc', zorder=0)

    elif chart_type == 'pie':
        # Убираем нулевые значения
        filtered = [(l, d) for l, d in zip(labels, data) if d > 0]
        if not filtered:
            plt.close(fig)
            return None
        labels_f = [f[0] for f in filtered]
        data_f = [f[1] for f in filtered]
        colors_f = CHART_COLORS[:len(data_f)]

        wedges, texts, autotexts = ax.pie(
            data_f, labels=labels_f, autopct='%1.0f%%',
            colors=colors_f, startangle=90,
            textprops={'color': '#1e1e2e', 'fontsize': 8},
            pctdistance=0.75, wedgeprops={'edgecolor': '#ffffff', 'linewidth': 1},
        )
        for autotext in autotexts:
            autotext.set_color('#1e1e2e')
            autotext.set_fontweight('bold')
            autotext.set_fontsize(8)

    ax.set_title(title, color='#1e1e2e', fontsize=12, fontweight='bold', pad=12)
    plt.tight_layout()

    buf = io.BytesIO()
    fig.savefig(buf, format='png', facecolor='#ffffff', bbox_inches='tight')
    plt.close(fig)
    buf.seek(0)
    return buf


# ═══════════════════════════════════════════════════════════
#  СТАТИСТИЧЕСКИЙ ОТЧЁТ
# ═══════════════════════════════════════════════════════════
class StatisticalReport(PDFReporter):
    """Статистический отчёт: метрики, графики, таблицы."""

    def __init__(self):
        super().__init__()
        self.metrics = {}

    def _connect(self):
        return mysql.connector.connect(**DB_CONFIG)

    def _count(self, cur, sql):
        cur.execute(sql)
        return cur.fetchone()[0]

    def _fetch(self, cur, sql):
        cur.execute(sql)
        return cur.fetchall()

    def collect_data(self):
        conn = self._connect()
        cur = conn.cursor()

        # Основные метрики
        self.metrics['routes'] = self._count(cur, "SELECT COUNT(*) FROM route WHERE is_deleted = 0")
        self.metrics['tours'] = self._count(cur, "SELECT COUNT(*) FROM tour")
        self.metrics['users'] = self._count(cur, "SELECT COUNT(*) FROM user_account")
        self.metrics['reviews'] = self._count(cur, "SELECT COUNT(*) FROM review")
        self.metrics['imports'] = self._count(cur, "SELECT COUNT(*) FROM audit_log WHERE action = 'Импорт данных'")
        self.metrics['errors'] = self._count(cur, "SELECT COUNT(*) FROM audit_log WHERE result = 'Ошибка'")

        # Распределение маршрутов по типам
        self.metrics['routes_by_type'] = self._fetch(cur,
            "SELECT route_type, COUNT(*) AS cnt FROM route WHERE is_deleted = 0 GROUP BY route_type ORDER BY cnt DESC")

        # Распределение туров по статусам
        self.metrics['tours_by_status'] = self._fetch(cur,
            "SELECT ts.name, COUNT(t.id) AS cnt FROM tour_status ts "
            "LEFT JOIN tour t ON t.tour_status_id = ts.id GROUP BY ts.id, ts.name ORDER BY cnt DESC")

        # Топ-10 маршрутов по рейтингу
        self.metrics['top_routes'] = self._fetch(cur,
            "SELECT r.name, r.route_type, r.distance_km, r.duration_h, "
            "COALESCE(AVG(rev.rating), 0) AS avg_rating, COUNT(rev.id) AS review_count "
            "FROM route r LEFT JOIN review rev ON rev.route_id = r.id "
            "WHERE r.is_deleted = 0 GROUP BY r.id ORDER BY avg_rating DESC, review_count DESC LIMIT 10")

        # Активность по дням (аудит-лог за 30 дней)
        self.metrics['audit_30d'] = self._fetch(cur,
            "SELECT DATE(created_at) AS d, COUNT(*) AS cnt FROM audit_log "
            "WHERE created_at >= DATE_SUB(NOW(), INTERVAL 30 DAY) GROUP BY DATE(created_at) ORDER BY d")

        # Топ-5 пользователей по маршрутам
        self.metrics['top_authors'] = self._fetch(cur,
            "SELECT u.name, COUNT(r.id) AS cnt FROM user_account u "
            "LEFT JOIN route r ON r.user_account_id = u.id AND r.is_deleted = 0 "
            "GROUP BY u.id ORDER BY cnt DESC LIMIT 5")

        cur.close()
        conn.close()
        return True

    def create_metrics_table(self):
        """Таблица основных метрик."""
        data = [
            [Paragraph("Метрика", self.table_header_style),
             Paragraph("Значение", self.table_header_style)],
            [Paragraph("Маршруты (активные)", self.table_cell_style),
             Paragraph(str(self.metrics['routes']), self.table_cell_center)],
            [Paragraph("Туры", self.table_cell_style),
             Paragraph(str(self.metrics['tours']), self.table_cell_center)],
            [Paragraph("Пользователи", self.table_cell_style),
             Paragraph(str(self.metrics['users']), self.table_cell_center)],
            [Paragraph("Отзывы", self.table_cell_style),
             Paragraph(str(self.metrics['reviews']), self.table_cell_center)],
            [Paragraph("Импорты данных", self.table_cell_style),
             Paragraph(str(self.metrics['imports']), self.table_cell_center)],
            [Paragraph("Ошибки API", self.table_cell_style),
             Paragraph(str(self.metrics['errors']), self.table_cell_center)],
        ]
        t = Table(data, colWidths=[110 * mm, 50 * mm])
        t.setStyle(self.make_table_style(len(data)))
        return t

    def create_routes_by_type_table(self):
        """Таблица маршрутов по типам."""
        data = [[Paragraph("Тип маршрута", self.table_header_style),
                 Paragraph("Количество", self.table_header_style),
                 Paragraph("Доля", self.table_header_style)]]
        total = self.metrics['routes'] or 1
        for row in self.metrics['routes_by_type']:
            pct = row[1] / total * 100
            data.append([
                Paragraph(str(row[0]), self.table_cell_style),
                Paragraph(str(row[1]), self.table_cell_center),
                Paragraph(f"{pct:.0f}%", self.table_cell_center),
            ])
        t = Table(data, colWidths=[70 * mm, 50 * mm, 40 * mm])
        t.setStyle(self.make_table_style(len(data)))
        return t

    def create_tours_by_status_table(self):
        """Таблица туров по статусам."""
        data = [[Paragraph("Статус", self.table_header_style),
                 Paragraph("Количество", self.table_header_style),
                 Paragraph("Доля", self.table_header_style)]]
        total = self.metrics['tours'] or 1
        for row in self.metrics['tours_by_status']:
            pct = row[1] / total * 100
            data.append([
                Paragraph(str(row[0]), self.table_cell_style),
                Paragraph(str(row[1]), self.table_cell_center),
                Paragraph(f"{pct:.0f}%", self.table_cell_center),
            ])
        t = Table(data, colWidths=[70 * mm, 50 * mm, 40 * mm])
        t.setStyle(self.make_table_style(len(data)))
        return t

    def create_top_routes_table(self):
        """Таблица топ-10 маршрутов."""
        data = [[
            Paragraph("#", self.table_header_style),
            Paragraph("Название", self.table_header_style),
            Paragraph("Тип", self.table_header_style),
            Paragraph("Дист. (км)", self.table_header_style),
            Paragraph("Длит. (ч)", self.table_header_style),
            Paragraph("Рейтинг", self.table_header_style),
            Paragraph("Отзывов", self.table_header_style),
        ]]
        for i, row in enumerate(self.metrics['top_routes'], 1):
            data.append([
                Paragraph(str(i), self.table_cell_center),
                Paragraph(str(row[0])[:30], self.table_cell_style),
                Paragraph(str(row[1]), self.table_cell_center),
                Paragraph(str(row[2]), self.table_cell_center),
                Paragraph(str(row[3]), self.table_cell_center),
                Paragraph(f"{float(row[4]):.1f}", self.table_cell_center),
                Paragraph(str(row[5]), self.table_cell_center),
            ])
        t = Table(data, colWidths=[10*mm, 45*mm, 22*mm, 22*mm, 20*mm, 20*mm, 18*mm])
        t.setStyle(self.make_table_style(len(data)))
        return t

    def create_analysis_text(self):
        """Текстовый блок анализа."""
        m = self.metrics
        text = (
            f"<b>Ключевые показатели:</b><br/><br/>"
            f"• В базе данных зарегистрировано <b>{m['routes']}</b> активных маршрутов, "
            f"<b>{m['tours']}</b> туров, <b>{m['users']}</b> пользователей.<br/>"
            f"• Пользователи оставили <b>{m['reviews']}</b> отзывов.<br/>"
            f"• Выполнено <b>{m['imports']}</b> операций импорта данных, "
            f"зафиксировано <b>{m['errors']}</b> ошибок API.<br/><br/>"
            f"<b>Выводы:</b><br/><br/>"
            f"• Статистика отражает текущее состояние базы данных приложения «Легенды Пармы».<br/>"
            f"• Данные используются для мониторинга активности пользователей и качества сервиса.<br/>"
            f"• Отчёт сформирован автоматически {datetime.now().strftime('%d.%m.%Y в %H:%M')}.<br/>"
        )
        return Paragraph(text, self.normal_style)

    def generate_report(self, filename=None):
        """Генерация полного статистического отчёта."""
        if not filename:
            ts = datetime.now().strftime('%Y%m%d_%H%M%S')
            filename = str(PROJECT_ROOT / f'statistical_report_{ts}.pdf')

        success = self.collect_data()
        if not success:
            logging.error("Не удалось собрать данные")
            return False

        doc = SimpleDocTemplate(
            filename, pagesize=A4,
            leftMargin=18 * mm, rightMargin=18 * mm,
            topMargin=18 * mm, bottomMargin=18 * mm,
        )
        story = []

        # ── Титульная страница ──
        story.append(Spacer(1, 35 * mm))
        story.append(Paragraph("ЛЕГЕНДЫ ПАРМЫ", self.title_style))
        story.append(Paragraph("Статистический отчёт", self.subtitle_style))
        story.append(Spacer(1, 8 * mm))
        story.append(Paragraph(
            f"Дата формирования: {datetime.now().strftime('%d.%m.%Y %H:%M')}",
            ParagraphStyle('Date', parent=self.normal_style, alignment=1, textColor=TEXT_DIM)))
        story.append(Spacer(1, 15 * mm))
        story.append(Paragraph(
            "Автоматическая система отчётности приложения «Легенды Пармы»",
            ParagraphStyle('Author', parent=self.normal_style, alignment=1, textColor=TEXT_DIM)))
        story.append(PageBreak())

        # ── Раздел 1: Общая статистика ──
        story.append(Paragraph("1. ОБЩАЯ СТАТИСТИКА СИСТЕМЫ", self.heading_style))
        story.append(Spacer(1, 3 * mm))
        story.append(self.create_metrics_table())
        story.append(PageBreak())

        # ── Раздел 2: Маршруты по типам ──
        story.append(Paragraph("2. МАРШРУТЫ ПО ТИПАМ", self.heading_style))
        story.append(Spacer(1, 3 * mm))
        story.append(self.create_routes_by_type_table())
        story.append(Spacer(1, 5 * mm))
        chart = generate_chart_image(
            'pie',
            labels=[r[0] for r in self.metrics['routes_by_type']],
            data=[r[1] for r in self.metrics['routes_by_type']],
            title='Распределение маршрутов по типам'
        )
        if chart:
            story.append(Paragraph("Диаграмма распределения:", self.normal_style))
            story.append(Image(chart, width=140 * mm, height=75 * mm))
        story.append(PageBreak())

        # ── Раздел 3: Туры по статусам ──
        story.append(Paragraph("3. ТУРЫ ПО СТАТУСАМ", self.heading_style))
        story.append(Spacer(1, 3 * mm))
        story.append(self.create_tours_by_status_table())
        story.append(Spacer(1, 5 * mm))
        chart = generate_chart_image(
            'pie',
            labels=[r[0] for r in self.metrics['tours_by_status']],
            data=[r[1] for r in self.metrics['tours_by_status']],
            title='Распределение туров по статусам'
        )
        if chart:
            story.append(Paragraph("Диаграмма распределения:", self.normal_style))
            story.append(Image(chart, width=140 * mm, height=75 * mm))
        story.append(PageBreak())

        # ── Раздел 4: Топ-10 маршрутов ──
        story.append(Paragraph("4. ТОП-10 МАРШРУТОВ ПО РЕЙТИНГУ", self.heading_style))
        story.append(Spacer(1, 3 * mm))
        story.append(self.create_top_routes_table())
        story.append(PageBreak())

        # ── Раздел 5: Столбчатая диаграмма ──
        story.append(Paragraph("5. СРАВНЕНИЕ ОСНОВНЫХ ПОКАЗАТЕЛЕЙ", self.heading_style))
        story.append(Spacer(1, 3 * mm))
        chart = generate_chart_image(
            'bar',
            labels=['Маршруты', 'Туры', 'Пользователи', 'Импорты', 'Отзывы', 'Ошибки API'],
            data=[self.metrics['routes'], self.metrics['tours'], self.metrics['users'],
                  self.metrics['imports'], self.metrics['reviews'], self.metrics['errors']],
            title='Общая статистика'
        )
        if chart:
            story.append(Image(chart, width=155 * mm, height=80 * mm))
        story.append(Spacer(1, 10 * mm))

        # ── Раздел 6: Анализ ──
        story.append(Paragraph("6. АНАЛИЗ ДАННЫХ И ВЫВОДЫ", self.heading_style))
        story.append(Spacer(1, 3 * mm))
        story.append(self.create_analysis_text())

        story.append(Spacer(1, 15 * mm))
        story.append(Paragraph(
            f"Отчёт сформирован: {datetime.now().strftime('%d.%m.%Y %H:%M:%S')}",
            self.small_style))

        doc.build(story)
        logging.info(f"Статистический отчёт создан: {filename}")
        return True


# ═══════════════════════════════════════════════════════════
#  ДЕТАЛЬНЫЙ ОТЧЁТ
# ═══════════════════════════════════════════════════════════
class DetailedReport(PDFReporter):
    """Детальный отчёт по маршрутам или турам."""

    def __init__(self, report_type='routes'):
        super().__init__()
        self.report_type = report_type

    def _connect(self):
        return mysql.connector.connect(**DB_CONFIG)

    def generate_report(self, filename=None):
        if not filename:
            ts = datetime.now().strftime('%Y%m%d_%H%M%S')
            filename = str(PROJECT_ROOT / f'detailed_{self.report_type}_{ts}.pdf')

        conn = self._connect()
        cur = conn.cursor()

        if self.report_type == 'routes':
            cur.execute("""
                SELECT r.name, r.route_type, r.region, r.distance_km, r.duration_h,
                       u.name AS author,
                       COALESCE(AVG(rev.rating), 0) AS avg_rating,
                       COUNT(rev.id) AS review_count
                FROM route r
                JOIN user_account u ON r.user_account_id = u.id
                LEFT JOIN review rev ON rev.route_id = r.id
                WHERE r.is_deleted = 0
                GROUP BY r.id ORDER BY r.id DESC
            """)
            rows = cur.fetchall()
            title = 'Детальный отчёт: Маршруты'
            hdr = ['#', 'Название', 'Тип', 'Регион', 'Дист.', 'Длит.', 'Рейтинг', 'Отзывов', 'Автор']
            col_w = [10*mm, 38*mm, 18*mm, 28*mm, 16*mm, 14*mm, 16*mm, 14*mm, 24*mm]
            data_rows = []
            for i, r in enumerate(rows, 1):
                # r[0]=name r[1]=type r[2]=region r[3]=dist r[4]=dur r[5]=author r[6]=avg_rating r[7]=review_count
                avg_rating = float(r[6]) if r[6] else 0
                data_rows.append([
                    Paragraph(str(i), self.table_cell_center),
                    Paragraph(str(r[0])[:25], self.table_cell_style),
                    Paragraph(str(r[1]), self.table_cell_center),
                    Paragraph(str(r[2])[:15], self.table_cell_style),
                    Paragraph(f"{r[3]}", self.table_cell_center),
                    Paragraph(f"{r[4]}ч", self.table_cell_center),
                    Paragraph(f"{avg_rating:.1f}", self.table_cell_center),
                    Paragraph(str(r[7]), self.table_cell_center),
                    Paragraph(str(r[5])[:15], self.table_cell_style),
                ])
        else:
            cur.execute("""
                SELECT t.name, t.start_date, t.end_date, ts.name AS status, u.name AS organizer,
                       (SELECT COUNT(*) FROM route_tour rt WHERE rt.tour_id = t.id) AS route_count
                FROM tour t
                JOIN tour_status ts ON t.tour_status_id = ts.id
                JOIN user_account u ON t.user_account_id = u.id
                ORDER BY t.start_date DESC
            """)
            rows = cur.fetchall()
            title = 'Детальный отчёт: Туры'
            hdr = ['#', 'Название', 'Начало', 'Конец', 'Статус', 'Маршр.', 'Организатор']
            col_w = [10*mm, 40*mm, 24*mm, 24*mm, 24*mm, 16*mm, 30*mm]
            data_rows = []
            for i, r in enumerate(rows, 1):
                sd = r[1].strftime('%d.%m.%Y') if r[1] else '—'
                ed = r[2].strftime('%d.%m.%Y') if r[2] else '—'
                data_rows.append([
                    Paragraph(str(i), self.table_cell_center),
                    Paragraph(str(r[0])[:25], self.table_cell_style),
                    Paragraph(sd, self.table_cell_center),
                    Paragraph(ed, self.table_cell_center),
                    Paragraph(str(r[3]), self.table_cell_center),
                    Paragraph(str(r[5]), self.table_cell_center),
                    Paragraph(str(r[4])[:15], self.table_cell_style),
                ])

        cur.close()
        conn.close()

        # Построение документа
        doc = SimpleDocTemplate(
            filename, pagesize=A4,
            leftMargin=15 * mm, rightMargin=15 * mm,
            topMargin=15 * mm, bottomMargin=15 * mm,
        )
        story = []

        # Титул
        story.append(Spacer(1, 20 * mm))
        story.append(Paragraph("ЛЕГЕНДЫ ПАРМЫ", self.title_style))
        story.append(Paragraph(title, self.subtitle_style))
        story.append(Spacer(1, 5 * mm))
        story.append(Paragraph(
            f"Дата: {datetime.now().strftime('%d.%m.%Y %H:%M')}  |  Записей: {len(data_rows)}",
            ParagraphStyle('Info', parent=self.normal_style, alignment=1, textColor=TEXT_DIM)))
        story.append(Spacer(1, 10 * mm))

        # Таблица
        full_data = [
            [Paragraph(h, self.table_header_style) for h in hdr]
        ] + data_rows
        t = Table(full_data, colWidths=col_w, repeatRows=1)
        t.setStyle(self.make_table_style(len(full_data)))
        story.append(t)

        story.append(Spacer(1, 10 * mm))
        story.append(Paragraph(
            f"Отчёт сформирован: {datetime.now().strftime('%d.%m.%Y %H:%M:%S')}",
            self.small_style))

        doc.build(story)
        logging.info(f"Детальный отчёт создан: {filename}")
        return True


# ═══════════════════════════════════════════════════════════
#  ТОЧКА ВХОДА
# ═══════════════════════════════════════════════════════════
def main():
    import argparse
    parser = argparse.ArgumentParser(description='Генерация PDF-отчётов Legends Parma')
    parser.add_argument('type', choices=['statistical', 'detailed'], help='Тип отчёта')
    parser.add_argument('--report-type', '--type', choices=['routes', 'tours'], default='routes', dest='report_type', help='Для detailed')
    parser.add_argument('--output', '-o', type=str, default=None, help='Путь к файлу')
    args = parser.parse_args()

    if args.type == 'statistical':
        report = StatisticalReport()
        report.generate_report(filename=args.output)
    else:
        report = DetailedReport(report_type=args.report_type)
        report.generate_report(filename=args.output)


if __name__ == '__main__':
    main()
