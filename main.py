import sys
import os
import re
from PySide6.QtWidgets import *
from PySide6.QtCore import *
from PySide6.QtGui import *

class DuilibToQtConverter:
    WIDGET_MAP = {
        'Window': 'QMainWindow',
        'VerticalLayout': 'QVBoxLayout',
        'HorizontalLayout': 'QHBoxLayout',
        'Label': 'QLabel',
        'Button': 'QPushButton',
        'Edit': 'QLineEdit',
        'ComboBox': 'QComboBox',
        'CheckBox': 'QCheckBox',
        'Option': 'QRadioButton',
        'List': 'QListWidget',
        'ListLabelElement': 'QListWidgetItem',
        'ListContainerElement': 'QListWidgetItem',
        'Progress': 'QProgressBar',
        'Slider': 'QSlider',
        'Control': 'QSpacerItem',
        'ListHeader': 'QHeaderView',
        'ListHeaderItem': 'QHeaderView'
    }
    IGNORE_TAGS = ['Style', 'Font', 'Default', 'Include']
    LAYOUT_TAGS = ['VerticalLayout', 'HorizontalLayout']

    def __init__(self):
        self.reset()

    def reset(self):
        self.widget_counter = 0
        self.layout_counter = 0
        self.ui_content = []
        self.indent_level = 0
        self.errors = []
        self.warnings = []
        self.debug = []
        self.used_names = set()

    def convert(self, xml_file: str, output_file: str) -> bool:
        self.reset()
        try:
            with open(xml_file, 'r', encoding='utf-8') as f:
                content = f.read()

            root = self._parse_manual(content)
            if root is None:
                raise Exception("手动解析失败")

            self.debug.append(f"解析成功，根标签: {root['tag']}")
            self.debug.append(f"根子元素数量: {len(root['children'])}")
            self._debug_print_tree(root)

            self._write_header(root)
            self._process_children(root, 'centralwidget')
            self._write_footer()

            for msg in self.debug:
                self.warnings.append(f"[DEBUG] {msg}")

            with open(output_file, 'w', encoding='utf-8') as f:
                f.write('\n'.join(self.ui_content))

            return True

        except Exception as e:
            self.errors.append(f"转换错误: {str(e)}")
            import traceback
            self.errors.append(traceback.format_exc())
            return False

    # ========== 预处理 ==========
    def _preprocess_attrs(self, content: str) -> str:
        def replace_angle(m):
            key = m.group(1)
            quote = m.group(2)
            val = m.group(3)
            val = val.replace('<', '&lt;').replace('>', '&gt;')
            return f'{key}={quote}{val}{quote}'
        content = re.sub(r'(\w+)\s*=\s*(["\'])([^"\']*?)\2', replace_angle, content, flags=re.DOTALL)
        return content

    # ========== 手动解析器 ==========
    def _parse_manual(self, content: str):
        content = self._preprocess_attrs(content)
        content = re.sub(r'<\?xml.*?\?>', '', content, flags=re.DOTALL)
        content = re.sub(r'<!--.*?-->', '', content, flags=re.DOTALL)

        tag_pattern = re.compile(r'</?(\w+)(?:\s+([^>]*?))?\s*/?>', re.I)
        pos = 0
        root = None
        stack = []
        self.debug.append("开始解析...")

        while pos < len(content):
            m = tag_pattern.search(content, pos)
            if not m:
                break
            tag_text = m.group(0)
            tag_name = m.group(1)
            attrs_str = m.group(2) if m.group(2) else ''
            pos = m.end()

            is_end = tag_text.startswith('</')
            is_self_closing = tag_text.endswith('/>') or (tag_text.endswith('/') and not tag_text.endswith('/>'))

            if is_end:
                if stack and stack[-1]['tag'].lower() == tag_name.lower():
                    stack.pop()
                else:
                    self.debug.append(f"忽略不匹配结束标签 {tag_name}")
                continue

            attrs = {}
            if attrs_str:
                attr_pattern = re.compile(r'(\w+)\s*=\s*(["\'])([^"\']*?)\2', re.DOTALL)
                for am in attr_pattern.finditer(attrs_str):
                    key = am.group(1)
                    val = am.group(3)
                    if key not in attrs:
                        attrs[key] = val
                    else:
                        self.debug.append(f"重复属性 {key}，忽略")

            node = {'tag': tag_name, 'attrs': attrs, 'children': [], 'text': ''}

            if is_self_closing:
                if stack:
                    stack[-1]['children'].append(node)
                continue

            if stack:
                stack[-1]['children'].append(node)
                stack.append(node)
            else:
                root = node
                stack.append(node)

        if stack:
            self.debug.append(f"解析结束，栈中剩余: {[n['tag'] for n in stack]}")
        return root

    def _debug_print_tree(self, node, indent=0):
        for child in node['children']:
            self.debug.append(f"{'  ' * indent}子元素: {child['tag']}, 属性: {child['attrs']}")
            self._debug_print_tree(child, indent+1)

    def _sanitize_name(self, name: str) -> str:
        if not name:
            return 'widget'
        name = re.sub(r'[^a-zA-Z0-9_]', '_', name)
        if name and name[0].isdigit():
            name = '_' + name
        return name

    def _get_unique_name(self, base_name: str) -> str:
        base_name = self._sanitize_name(base_name)
        if not base_name:
            base_name = 'widget'
        if base_name not in self.used_names:
            self.used_names.add(base_name)
            return base_name
        counter = 1
        while f"{base_name}_{counter}" in self.used_names:
            counter += 1
        new_name = f"{base_name}_{counter}"
        self.used_names.add(new_name)
        return new_name

    def _write_header(self, root):
        size = root['attrs'].get('size', '600,840')
        parts = size.split(',')
        width = parts[0] if len(parts) > 0 else '600'
        height = parts[1] if len(parts) > 1 else '840'
        caption = root['attrs'].get('caption', 'Duilib Application')
        if caption == '0,0,0,32':
            caption = 'Duilib Application'

        self.ui_content.extend([
            '<?xml version="1.0" encoding="UTF-8"?>',
            '<ui version="4.0">',
            ' <class>MainWindow</class>',
            ' <widget class="QMainWindow" name="MainWindow">',
            '  <property name="geometry">',
            '   <rect>',
            f'    <x>0</x>',
            f'    <y>0</y>',
            f'    <width>{width}</width>',
            f'    <height>{height}</height>',
            '   </rect>',
            '  </property>',
            '  <property name="windowTitle">',
            f'   <string>{caption}</string>',
            '  </property>',
            '  <widget class="QWidget" name="centralwidget">'
        ])
        self.indent_level = 2

    def _write_footer(self):
        self.ui_content.extend([
            '  </widget>',
            ' </widget>',
            '</ui>'
        ])

    def _indent(self, level: int = None):
        if level is None:
            level = self.indent_level
        return ' ' * (level * 2)

    def _write_line(self, line: str, level: int = None):
        if level is None:
            level = self.indent_level
        self.ui_content.append(self._indent(level) + line)

    # ========== 处理逻辑 ==========
    def _process_children(self, node, parent_name):
        for child in node['children']:
            tag = child['tag']
            self.debug.append(f"处理标签: {tag}")
            if any(tag.lower() == t.lower() for t in self.IGNORE_TAGS):
                self.debug.append(f"  忽略: {tag}")
                continue
            elif any(tag.lower() == t.lower() for t in self.LAYOUT_TAGS):
                self.debug.append(f"  处理布局: {tag}")
                self._process_layout(child, parent_name, tag)
            elif tag.lower() == 'control':
                self.debug.append(f"  处理Spacer")
                self._process_spacer(child, parent_name)
            else:
                self.debug.append(f"  处理控件: {tag}")
                self._process_widget(child, parent_name, tag)

    # ========== 核心修复：跳过标题栏布局 ==========
    def _process_layout(self, node, parent_name, layout_type):
        # 跳过标题栏布局（name 为 ::caption）
        if node['attrs'].get('name', '') == '::caption':
            self.debug.append(f"  跳过标题栏布局 {layout_type}")
            return

        layout_name = f'layout_{self.layout_counter}'
        self.layout_counter += 1
        is_vertical = layout_type.lower() == 'verticallayout'
        qt_layout = 'QVBoxLayout' if is_vertical else 'QHBoxLayout'

        self._write_line(f'<layout class="{qt_layout}" name="{layout_name}">')
        self.indent_level += 1

        margin = node['attrs'].get('padding', '0,0,0,0')
        if margin and margin != '0,0,0,0':
            parts = margin.split(',')
            if len(parts) == 4:
                margins = ['left', 'top', 'right', 'bottom']
                for i, m in enumerate(margins):
                    if parts[i] != '0':
                        self._write_line(f'<property name="{m}Margin">')
                        self._write_line(f' <number>{parts[i]}</number>', self.indent_level + 1)
                        self._write_line('</property>')

        children = node['children']
        total = len(children)
        self.debug.append(f"  布局 {layout_type} 共有 {total} 个子元素")
        for idx, child in enumerate(children):
            tag = child['tag']
            self.debug.append(f"  布局内标签[{idx}/{total}]: {tag}")
            if any(tag.lower() == t.lower() for t in self.IGNORE_TAGS):
                continue
            self._write_line('<item>')
            self.indent_level += 1
            try:
                if any(tag.lower() == t.lower() for t in self.LAYOUT_TAGS):
                    self._process_layout(child, parent_name, tag)
                elif tag.lower() == 'control':
                    self._process_spacer(child, parent_name)
                else:
                    self._process_widget(child, parent_name, tag)
            except Exception as e:
                self.errors.append(f"处理子元素 {tag} 时出错: {e}")
                self.debug.append(f"  错误: {e}")
            self.indent_level -= 1
            self._write_line('</item>')
        self.debug.append(f"  布局 {layout_type} 处理完成")

        self.indent_level -= 1
        self._write_line(f'</layout>')

    def _process_widget(self, node, parent_name, tag):
        try:
            qt_type = 'QWidget'
            for key, value in self.WIDGET_MAP.items():
                if key.lower() == tag.lower():
                    qt_type = value
                    break
            if tag.lower() == 'option':
                qt_type = 'QRadioButton'

            raw_name = node['attrs'].get('name', f'{tag}_{self.widget_counter}')
            if not raw_name:
                raw_name = f'{tag}_{self.widget_counter}'
            widget_name = self._get_unique_name(raw_name)
            self.widget_counter += 1

            self._write_line(f'<widget class="{qt_type}" name="{widget_name}">')
            self.indent_level += 1

            self._process_properties(node, qt_type)

            # 处理 ComboBox 子项
            if tag.lower() == 'combobox':
                option_count = 0
                for child in node['children']:
                    if child['tag'].lower() == 'listlabelelement':
                        try:
                            text = child['attrs'].get('text', '')
                            if option_count >= 100:
                                self.debug.append(f"  警告: ComboBox 选项超过100个，已截断")
                                break
                            selected = child['attrs'].get('selected', 'false') == 'true'
                            self._write_line('<item>')
                            self._write_line(' <property name="text">', self.indent_level+1)
                            self._write_line(f'  <string>{text}</string>', self.indent_level+2)
                            self._write_line(' </property>', self.indent_level+1)
                            if selected:
                                self._write_line(' <property name="selected">', self.indent_level+1)
                                self._write_line('  <bool>true</bool>', self.indent_level+2)
                                self._write_line(' </property>', self.indent_level+1)
                            self._write_line('</item>')
                            option_count += 1
                        except Exception as e:
                            self.debug.append(f"  处理 ComboBox 子项出错: {e}")

            # 处理 List 子项
            if tag.lower() == 'list':
                for child in node['children']:
                    if child['tag'].lower() == 'listtextelement':
                        try:
                            text = child['attrs'].get('text', '')
                            self._write_line('<item>')
                            self._write_line(' <property name="text">', self.indent_level+1)
                            self._write_line(f'  <string>{text}</string>', self.indent_level+2)
                            self._write_line(' </property>', self.indent_level+1)
                            self._write_line('</item>')
                        except Exception as e:
                            self.debug.append(f"  处理 ListTextElement 出错: {e}")
                    elif child['tag'].lower() == 'listcontainerelement':
                        try:
                            text = child['attrs'].get('text', '')
                            if text:
                                self._write_line('<item>')
                                self._write_line(' <property name="text">', self.indent_level+1)
                                self._write_line(f'  <string>{text}</string>', self.indent_level+2)
                                self._write_line(' </property>', self.indent_level+1)
                                self._write_line('</item>')
                        except Exception as e:
                            self.debug.append(f"  处理 ListContainerElement 出错: {e}")

            self.indent_level -= 1
            self._write_line('</widget>')
        except Exception as e:
            self.errors.append(f"处理控件 {tag} 时出错: {e}")
            self.debug.append(f"  控件 {tag} 处理错误: {e}")

    def _process_spacer(self, node, parent_name):
        try:
            width = int(node['attrs'].get('width', '0'))
            height = int(node['attrs'].get('height', '0'))
            if width == 0 and height == 0:
                width = 10
                height = 10
            orientation = 'Qt::Horizontal' if width > height else 'Qt::Vertical'
            spacer_name = self._get_unique_name(f'spacer_{self.widget_counter}')
            self.widget_counter += 1

            self._write_line(f'<spacer name="{spacer_name}">')
            self.indent_level += 1
            self._write_line('<property name="orientation">')
            self._write_line(f' <enum>{orientation}</enum>', self.indent_level+1)
            self._write_line('</property>')
            self._write_line('<property name="sizeType">')
            self._write_line(' <enum>Qt::Expanding</enum>', self.indent_level+1)
            self._write_line('</property>')
            self._write_line('<property name="sizeHint">')
            self._write_line(' <size>', self.indent_level+1)
            self._write_line(f'  <width>{width if width > 0 else 10}</width>', self.indent_level+2)
            self._write_line(f'  <height>{height if height > 0 else 10}</height>', self.indent_level+2)
            self._write_line(' </size>', self.indent_level+1)
            self._write_line('</property>')
            self.indent_level -= 1
            self._write_line('</spacer>')
        except Exception as e:
            self.errors.append(f"处理 Spacer 时出错: {e}")

    def _process_properties(self, node, qt_type):
        for attr, value in node['attrs'].items():
            attr_lower = attr.lower()
            if attr_lower in ['style', 'padding', 'pos', 'bkimage', 'showhtml',
                              'keyboard', 'wheel', 'disabledtextcolor', 'valign',
                              'textpadding', 'textcolor', 'align', 'group', 'name']:
                continue
            try:
                if attr_lower == 'text':
                    self._write_line('<property name="text">')
                    self._write_line(f' <string>{value}</string>', self.indent_level+1)
                    self._write_line('</property>')
                elif attr_lower == 'width':
                    self._write_line('<property name="fixedWidth">')
                    self._write_line(f' <number>{value}</number>', self.indent_level+1)
                    self._write_line('</property>')
                elif attr_lower == 'height':
                    self._write_line('<property name="fixedHeight">')
                    self._write_line(f' <number>{value}</number>', self.indent_level+1)
                    self._write_line('</property>')
                elif attr_lower == 'visible':
                    self._write_line('<property name="visible">')
                    self._write_line(f' <bool>{value.lower() == "true"}</bool>', self.indent_level+1)
                    self._write_line('</property>')
                elif attr_lower == 'enabled':
                    self._write_line('<property name="enabled">')
                    self._write_line(f' <bool>{value.lower() == "true"}</bool>', self.indent_level+1)
                    self._write_line('</property>')
                elif attr_lower == 'value':
                    self._write_line('<property name="value">')
                    self._write_line(f' <number>{value}</number>', self.indent_level+1)
                    self._write_line('</property>')
                elif attr_lower == 'range':
                    parts = value.split(',')
                    if len(parts) == 2:
                        self._write_line('<property name="minimum">')
                        self._write_line(f' <number>{parts[0]}</number>', self.indent_level+1)
                        self._write_line('</property>')
                        self._write_line('<property name="maximum">')
                        self._write_line(f' <number>{parts[1]}</number>', self.indent_level+1)
                        self._write_line('</property>')
                elif attr_lower == 'prompt':
                    self._write_line('<property name="placeholderText">')
                    self._write_line(f' <string>{value}</string>', self.indent_level+1)
                    self._write_line('</property>')
                elif attr_lower == 'selected':
                    if value == 'true' and qt_type in ['QCheckBox', 'QRadioButton']:
                        self._write_line('<property name="checked">')
                        self._write_line(' <bool>true</bool>', self.indent_level+1)
                        self._write_line('</property>')
                else:
                    pass
            except Exception as e:
                self.debug.append(f"  属性 {attr} 处理出错: {e}")

        # 为 Slider 添加 orientation 属性（水平）
        if qt_type == 'QSlider':
            if 'orientation' not in node['attrs']:
                style = node['attrs'].get('style', '').lower()
                if 'vertical' in style or 'v' in style:
                    orientation = 'Qt::Vertical'
                else:
                    orientation = 'Qt::Horizontal'
                self._write_line('<property name="orientation">')
                self._write_line(f' <enum>{orientation}</enum>', self.indent_level+1)
                self._write_line('</property>')


# ==================== GUI 部分（与之前相同） ====================
class ConverterGUI(QMainWindow):
    def __init__(self):
        super().__init__()
        self.converter = DuilibToQtConverter()
        self.current_file = None
        self.output_file = None
        self.init_ui()

    def init_ui(self):
        self.setWindowTitle('Duilib to Qt UI 转换工具 (PySide6)')
        self.setFixedSize(850, 650)
        self.setWindowIcon(self.create_icon())

        self.setStyleSheet("""
            QMainWindow { background: #f0f0f0; }
            QGroupBox {
                font-weight: bold;
                border: 2px solid #cccccc;
                border-radius: 5px;
                margin-top: 10px;
                padding-top: 10px;
            }
            QGroupBox::title {
                subcontrol-origin: margin;
                left: 10px;
                padding: 0 5px 0 5px;
            }
            QPushButton {
                background: qlineargradient(x1: 0, y1: 0, x2: 0, y2: 1,
                                          stop: 0 #f6f7fa, stop: 1 #dadbde);
                border: 1px solid #bbbbbb;
                border-radius: 3px;
                padding: 5px 15px;
                min-height: 25px;
            }
            QPushButton:hover {
                background: qlineargradient(x1: 0, y1: 0, x2: 0, y2: 1,
                                          stop: 0 #fafbfe, stop: 1 #e6e7ea);
            }
            QPushButton:pressed {
                background: qlineargradient(x1: 0, y1: 0, x2: 0, y2: 1,
                                          stop: 0 #dadbde, stop: 1 #f6f7fa);
            }
            QPushButton#convertBtn {
                background: qlineargradient(x1: 0, y1: 0, x2: 0, y2: 1,
                                          stop: 0 #5cb85c, stop: 1 #449d44);
                color: white;
                border: 1px solid #398439;
                font-weight: bold;
                min-height: 35px;
                font-size: 14px;
            }
            QPushButton#convertBtn:hover {
                background: qlineargradient(x1: 0, y1: 0, x2: 0, y2: 1,
                                          stop: 0 #6cc66c, stop: 1 #55b555);
            }
            QPushButton#convertBtn:disabled {
                background: #cccccc;
                border: 1px solid #aaaaaa;
                color: #666666;
            }
            QTextEdit {
                border: 1px solid #cccccc;
                border-radius: 3px;
                background: white;
                font-family: 'Consolas', 'Courier New', monospace;
                font-size: 10pt;
            }
            QLineEdit {
                border: 1px solid #cccccc;
                border-radius: 3px;
                padding: 5px;
                background: white;
            }
            QLineEdit:focus {
                border: 1px solid #5b9bd5;
            }
            QLabel#statusLabel {
                padding: 8px;
                border-radius: 3px;
                font-weight: bold;
            }
            QLabel#statusLabel.success {
                background: #d4edda;
                color: #155724;
                border: 1px solid #c3e6cb;
            }
            QLabel#statusLabel.error {
                background: #f8d7da;
                color: #721c24;
                border: 1px solid #f5c6cb;
            }
            QLabel#statusLabel.info {
                background: #d1ecf1;
                color: #0c5460;
                border: 1px solid #bee5eb;
            }
            QLabel#statusLabel.warning {
                background: #fff3cd;
                color: #856404;
                border: 1px solid #ffeeba;
            }
            QProgressBar {
                border: 1px solid #bbbbbb;
                border-radius: 3px;
                text-align: center;
                height: 20px;
            }
            QProgressBar::chunk {
                background: qlineargradient(x1: 0, y1: 0, x2: 1, y2: 0,
                                          stop: 0 #5cb85c, stop: 1 #449d44);
                border-radius: 3px;
            }
        """)

        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        main_layout = QVBoxLayout(central_widget)
        main_layout.setSpacing(10)
        main_layout.setContentsMargins(15, 15, 15, 15)

        title_widget = self.create_title_widget()
        main_layout.addWidget(title_widget)

        file_group = self.create_file_group()
        main_layout.addWidget(file_group)

        options_group = self.create_options_group()
        main_layout.addWidget(options_group)

        self.progress_bar = QProgressBar()
        self.progress_bar.setVisible(False)
        main_layout.addWidget(self.progress_bar)

        self.convert_btn = QPushButton('🚀 开始转换')
        self.convert_btn.setObjectName('convertBtn')
        self.convert_btn.clicked.connect(self.convert_file)
        self.convert_btn.setEnabled(False)
        main_layout.addWidget(self.convert_btn)

        self.status_label = QLabel('就绪')
        self.status_label.setObjectName('statusLabel')
        self.status_label.setWordWrap(True)
        main_layout.addWidget(self.status_label)

        log_group = self.create_log_group()
        main_layout.addWidget(log_group)

        bottom_layout = self.create_bottom_layout()
        main_layout.addLayout(bottom_layout)

    def create_title_widget(self) -> QWidget:
        widget = QWidget()
        layout = QHBoxLayout(widget)
        layout.setContentsMargins(0, 0, 0, 0)
        title_label = QLabel('Duilib 到 Qt UI 转换工具')
        title_label.setStyleSheet('font-size: 20px; font-weight: bold; color: #2c3e50;')
        title_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(title_label)
        version_label = QLabel('v1.0.0')
        version_label.setStyleSheet('color: #7f8c8d; font-size: 12px;')
        version_label.setAlignment(Qt.AlignmentFlag.AlignRight)
        layout.addWidget(version_label)
        return widget

    def create_file_group(self) -> QGroupBox:
        group = QGroupBox('📁 文件选择')
        layout = QVBoxLayout()
        input_layout = QHBoxLayout()
        input_layout.addWidget(QLabel('输入文件:'))
        self.input_file_edit = QLineEdit()
        self.input_file_edit.setPlaceholderText('选择 Duilib XML 文件...')
        self.input_file_edit.textChanged.connect(self.on_input_file_changed)
        input_layout.addWidget(self.input_file_edit)
        browse_btn = QPushButton('📂 浏览...')
        browse_btn.clicked.connect(self.browse_input_file)
        input_layout.addWidget(browse_btn)
        layout.addLayout(input_layout)

        output_layout = QHBoxLayout()
        output_layout.addWidget(QLabel('输出文件:'))
        self.output_file_edit = QLineEdit()
        self.output_file_edit.setPlaceholderText('选择输出 UI 文件位置...')
        output_layout.addWidget(self.output_file_edit)
        output_browse_btn = QPushButton('📂 浏览...')
        output_browse_btn.clicked.connect(self.browse_output_file)
        output_layout.addWidget(output_browse_btn)
        layout.addLayout(output_layout)
        group.setLayout(layout)
        return group

    def create_options_group(self) -> QGroupBox:
        group = QGroupBox('⚙️ 转换选项')
        layout = QHBoxLayout()
        self.auto_output_check = QCheckBox('自动生成输出文件名')
        self.auto_output_check.setChecked(True)
        self.auto_output_check.toggled.connect(self.toggle_auto_output)
        layout.addWidget(self.auto_output_check)
        layout.addStretch()
        self.overwrite_check = QCheckBox('覆盖已有文件')
        self.overwrite_check.setChecked(True)
        layout.addWidget(self.overwrite_check)
        group.setLayout(layout)
        return group

    def create_log_group(self) -> QGroupBox:
        group = QGroupBox('📋 转换日志')
        layout = QVBoxLayout()
        toolbar = QHBoxLayout()
        clear_log_btn = QPushButton('🗑️ 清空日志')
        clear_log_btn.clicked.connect(lambda: self.log_text.clear())
        toolbar.addWidget(clear_log_btn)
        toolbar.addStretch()
        copy_log_btn = QPushButton('📋 复制日志')
        copy_log_btn.clicked.connect(self.copy_log)
        toolbar.addWidget(copy_log_btn)
        layout.addLayout(toolbar)
        self.log_text = QTextEdit()
        self.log_text.setReadOnly(True)
        self.log_text.setMaximumHeight(200)
        layout.addWidget(self.log_text)
        group.setLayout(layout)
        return group

    def create_bottom_layout(self) -> QHBoxLayout:
        layout = QHBoxLayout()
        self.stats_label = QLabel('就绪')
        self.stats_label.setStyleSheet('color: #7f8c8d;')
        layout.addWidget(self.stats_label)
        layout.addStretch()
        about_btn = QPushButton('ℹ️ 关于')
        about_btn.clicked.connect(self.show_about)
        layout.addWidget(about_btn)
        return layout

    def create_icon(self) -> QIcon:
        pixmap = QPixmap(64, 64)
        pixmap.fill(QColor(52, 152, 219))
        painter = QPainter(pixmap)
        painter.setPen(QPen(QColor(255, 255, 255), 3))
        painter.setFont(QFont('Arial', 24, QFont.Weight.Bold))
        painter.drawText(pixmap.rect(), Qt.AlignmentFlag.AlignCenter, 'D2Q')
        painter.end()
        return QIcon(pixmap)

    def browse_input_file(self):
        file_path, _ = QFileDialog.getOpenFileName(self, '选择 Duilib XML 文件', '', 'XML Files (*.xml);;All Files (*.*)')
        if file_path:
            self.input_file_edit.setText(file_path)
            self.current_file = file_path
            if self.auto_output_check.isChecked():
                base_name = os.path.splitext(file_path)[0]
                self.output_file = base_name + '.ui'
                self.output_file_edit.setText(self.output_file)
            self.convert_btn.setEnabled(True)
            self.set_status(f'✅ 已选择文件: {os.path.basename(file_path)}', 'info')
            self.log_message(f'选择输入文件: {file_path}', 'INFO')

    def browse_output_file(self):
        file_path, _ = QFileDialog.getSaveFileName(self, '保存 UI 文件', '', 'UI Files (*.ui);;All Files (*.*)')
        if file_path:
            self.output_file_edit.setText(file_path)
            self.output_file = file_path
            self.auto_output_check.setChecked(False)

    def on_input_file_changed(self, text: str):
        if text and os.path.exists(text):
            self.convert_btn.setEnabled(True)
        else:
            self.convert_btn.setEnabled(False)

    def toggle_auto_output(self, checked: bool):
        if checked and self.current_file:
            base_name = os.path.splitext(self.current_file)[0]
            self.output_file = base_name + '.ui'
            self.output_file_edit.setText(self.output_file)
        elif checked:
            self.output_file_edit.clear()

    def set_status(self, message: str, status_type: str = 'info'):
        self.status_label.setText(message)
        self.status_label.setProperty('class', status_type)
        self.status_label.style().unpolish(self.status_label)
        self.status_label.style().polish(self.status_label)

    def log_message(self, message: str, level: str = 'INFO'):
        timestamp = QDateTime.currentDateTime().toString('hh:mm:ss')
        color = {'INFO': '#000000', 'WARNING': '#856404', 'ERROR': '#721c24', 'SUCCESS': '#155724'}.get(level, '#000000')
        html = f'<span style="color: {color};">[{timestamp}] [{level}] {message}</span>'
        self.log_text.append(html)
        self.log_text.verticalScrollBar().setValue(self.log_text.verticalScrollBar().maximum())
        self.update_stats()

    def update_stats(self):
        line_count = self.log_text.document().lineCount()
        self.stats_label.setText(f'日志行数: {line_count}')

    def copy_log(self):
        clipboard = QGuiApplication.clipboard()
        clipboard.setText(self.log_text.toPlainText())
        self.set_status('✅ 日志已复制到剪贴板', 'success')

    def show_progress(self, show: bool):
        self.progress_bar.setVisible(show)
        if show:
            self.progress_bar.setRange(0, 0)
        else:
            self.progress_bar.setRange(0, 100)
            self.progress_bar.setValue(100)

    def convert_file(self):
        input_file = self.input_file_edit.text().strip()
        output_file = self.output_file_edit.text().strip()
        if not input_file:
            self.set_status('❌ 请选择输入文件', 'error')
            return
        if not os.path.exists(input_file):
            self.set_status('❌ 输入文件不存在', 'error')
            return
        if not output_file:
            self.set_status('❌ 请指定输出文件', 'error')
            return
        if os.path.exists(output_file) and not self.overwrite_check.isChecked():
            reply = QMessageBox.question(self, '文件已存在', f'文件 {os.path.basename(output_file)} 已存在，是否覆盖？',
                                        QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                                        QMessageBox.StandardButton.No)
            if reply == QMessageBox.StandardButton.No:
                return
        self.convert_btn.setEnabled(False)
        self.show_progress(True)
        self.set_status('⏳ 正在转换...', 'info')
        self.log_message(f'开始转换: {input_file}', 'INFO')
        self.log_message(f'输出文件: {output_file}', 'INFO')
        self.convert_thread = ConvertThread(input_file, output_file)
        self.convert_thread.finished.connect(self.on_convert_finished)
        self.convert_thread.start()

    def on_convert_finished(self, success: bool, errors: list, warnings: list):
        self.convert_btn.setEnabled(True)
        self.show_progress(False)
        if warnings:
            for warning in warnings:
                self.log_message(f'⚠️ {warning}', 'WARNING')
        if success:
            self.set_status('✅ 转换成功！', 'success')
            self.log_message('转换完成！', 'SUCCESS')
            self.log_message(f'输出文件: {self.output_file}', 'INFO')
            reply = QMessageBox.question(self, '转换成功', f'文件已成功转换到:\n{self.output_file}\n\n是否打开输出文件所在文件夹？',
                                        QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                                        QMessageBox.StandardButton.Yes)
            if reply == QMessageBox.StandardButton.Yes:
                folder = os.path.dirname(self.output_file)
                if os.path.exists(folder):
                    QDesktopServices.openUrl(QUrl.fromLocalFile(folder))
                else:
                    self.set_status('⚠️ 输出文件夹不存在', 'warning')
        else:
            self.set_status('❌ 转换失败！', 'error')
            for error in errors:
                self.log_message(error, 'ERROR')

    def show_about(self):
        QMessageBox.about(self, '关于 Duilib to Qt UI 转换工具',
            '''<h3>Duilib to Qt UI 转换工具</h3>
            <p>版本: 7.1.0</p>
            <p>基于: PySide6</p>
            <p>功能: 将 Duilib XML 格式转换为 Qt UI 格式</p>
<p>wry 制作 （本项目使用DeepSeek辅助完成）</p>
            <p><b>主要特性:</b></p>
            <ul>
                <li>纯手动解析，不依赖任何 XML 解析库</li>
                <li>自动转义属性值中的 HTML 标签</li>
                <li>正确识别根标签，忽略前置自闭合标签</li>
                <li>完整保留布局结构</li>
                <li>自动跳过窗口标题栏布局（::caption）</li>
                <li>限制 ComboBox 选项数量防止溢出</li>
                <li>自动设置 Slider 方向为水平</li>
            </ul>
            <p style="color: #7f8c8d; font-size: 10pt;">使用 Python 和 PySide6 开发</p>''')


class ConvertThread(QThread):
    finished = Signal(bool, list, list)

    def __init__(self, input_file: str, output_file: str):
        super().__init__()
        self.input_file = input_file
        self.output_file = output_file

    def run(self):
        converter = DuilibToQtConverter()
        success = converter.convert(self.input_file, self.output_file)
        self.finished.emit(success, converter.errors, converter.warnings)


def main():
    app = QApplication(sys.argv)
    app.setApplicationName('Duilib to Qt UI Converter')
    app.setOrganizationName('Converter Tools')
    app.setStyle('Fusion')
    window = ConverterGUI()
    window.show()
    sys.exit(app.exec())


if __name__ == '__main__':
    main()