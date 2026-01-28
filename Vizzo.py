import customtkinter as ctk
import pandas as pd
import pyperclip as pe
from tkinter import filedialog, messagebox
from typing import Dict, List, Optional, Tuple, Any
import os
import logging
from pathlib import Path
from dataclasses import dataclass
from enum import Enum
import threading
from concurrent.futures import ThreadPoolExecutor
import json

# Gerar exe: pyinstaller --onefile --noconsole --icon=icon.ico --clean Vizzo.py

# Configuração de logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('app.log'),
        logging.StreamHandler()
    ]
)

ctk.set_appearance_mode("dark")
ctk.set_default_color_theme("blue")

class MessageType(Enum):
    """Tipos de mensagem para notificações"""
    SUCCESS = "success"
    ERROR = "error"
    INFO = "info"
    WARNING = "warning"

@dataclass
class InconsistencyItem:
    """Classe para representar um item de inconsistência"""
    uuid: str
    business_rules: str
    mandatory_fields: str
    structural_errors: str
    
    def has_inconsistency(self, filter_text: str) -> bool:
        """Verifica se o item contém a inconsistência especificada"""
        fields = [self.business_rules, self.mandatory_fields, self.structural_errors]
        return any(filter_text in field for field in fields if field)
    
    def get_all_inconsistencies(self) -> set:
        """Retorna todas as inconsistências do item"""
        inconsistencies = set()
        fields = [self.business_rules, self.mandatory_fields, self.structural_errors]
        
        for field in fields:
            if field and field.lower() != 'nan':
                items = [x.strip() for x in field.split(";") if x.strip()]
                inconsistencies.update(items)
        
        return inconsistencies

class ModernTheme:
    """Tema moderno da aplicação"""
    PRIMARY = "#2563eb"
    PRIMARY_HOVER = "#1d4ed8"
    PRIMARY_DARK = "#1e40af"
    
    SECONDARY = "#64748b"
    SECONDARY_HOVER = "#475569"
    
    SUCCESS = "#10b981"
    SUCCESS_HOVER = "#059669"
    SUCCESS_LIGHT = "#d1fae5"
    
    WARNING = "#f59e0b"
    WARNING_HOVER = "#d97706"
    WARNING_LIGHT = "#fef3c7"
    
    DANGER = "#ef4444"
    DANGER_HOVER = "#dc2626"
    DANGER_LIGHT = "#fee2e2"
    
    BACKGROUND = "#101010"
    SURFACE = "#252526"
    SURFACE_LIGHT = "#333333"
    TEXT_PRIMARY = "#ffffff"
    TEXT_SECONDARY = "#cbd5e1"
    BORDER = "#475569"
    
    ACCENT = "#8b5cf6"
    ACCENT_HOVER = "#7c3aed"

class AppConstants:
    """Constantes da aplicação"""
    TITLE = "Vizzo"
    WINDOW_SIZE = "900x700"
    MIN_SIZE = (800, 600)
    REQUIRED_COLUMNS = [
        'Tipo da Ficha', 
        'UUID', 
        'Validações de Regras Negócio',
        'Validações de Campos Obrigatórios', 
        'Erros Estruturais'
    ]
    ICON_PATH = os.path.join(os.path.dirname(__file__), "icon.ico")
    CONFIG_FILE = "app_config.json"
    MAX_RECENT_FILES = 5

class ConfigManager:
    """Gerenciador de configurações da aplicação"""
    
    def __init__(self, config_file: str):
        self.config_file = config_file
        self.default_config = {
            'recent_files': [],
            'last_window_size': AppConstants.WINDOW_SIZE,
            'theme': 'dark',
            'auto_copy_uuid': True,
            'show_notifications': True,
            'scale_factor': 1.0
        }
        self.config = self.load_config()
    
    def load_config(self) -> dict:
        """Carrega configurações do arquivo"""
        try:
            if os.path.exists(self.config_file):
                with open(self.config_file, 'r', encoding='utf-8') as f:
                    loaded_config = json.load(f)
                    config = self.default_config.copy()
                    config.update(loaded_config)
                    return config
        except Exception as e:
            logging.error(f"Erro ao carregar configurações: {e}")
        
        return self.default_config.copy()
    
    def save_config(self) -> None:
        """Salva configurações no arquivo"""
        try:
            with open(self.config_file, 'w', encoding='utf-8') as f:
                json.dump(self.config, f, indent=2, ensure_ascii=False)
        except Exception as e:
            logging.error(f"Erro ao salvar configurações: {e}")
    
    def add_recent_file(self, file_path: str) -> None:
        """Adiciona arquivo à lista de recentes"""
        recent_files = self.config.get('recent_files', [])
        if file_path in recent_files:
            recent_files.remove(file_path)
        recent_files.insert(0, file_path)
        recent_files = recent_files[:AppConstants.MAX_RECENT_FILES]
        self.config['recent_files'] = recent_files
        self.save_config()

class MessageManager:
    """Gerenciador de mensagens e notificações"""
    
    @staticmethod
    def show_message(parent, message_type: MessageType, title: str, message: str) -> None:
        colors = {
            MessageType.SUCCESS: (ModernTheme.SUCCESS, ModernTheme.SUCCESS_HOVER, "✅"),
            MessageType.ERROR: (ModernTheme.DANGER, ModernTheme.DANGER_HOVER, "❌"),
            MessageType.INFO: (ModernTheme.PRIMARY, ModernTheme.PRIMARY_HOVER, "ℹ️"),
            MessageType.WARNING: (ModernTheme.WARNING, ModernTheme.WARNING_HOVER, "⚠️")
        }
        
        color, hover_color, icon = colors[message_type]
        
        msg = ctk.CTkToplevel(parent)
        msg.title(title)
        msg.geometry("450x250")
        msg.resizable(False, False)
        msg.configure(fg_color=ModernTheme.SURFACE)
        
        msg.transient(parent)
        msg.grab_set()
        msg.update_idletasks()
        
        parent_x = parent.winfo_x()
        parent_y = parent.winfo_y()
        parent_width = parent.winfo_width()
        parent_height = parent.winfo_height()
        
        x = parent_x + (parent_width // 2) - (450 // 2)
        y = parent_y + (parent_height // 2) - (250 // 2)
        msg.geometry(f"450x250+{x}+{y}")
        msg.lift()
        msg.focus()
        
        ctk.CTkLabel(
            msg,
            text=icon,
            font=("Segoe UI", 48),
            text_color=color
        ).pack(pady=(20, 10))
        
        ctk.CTkLabel(
            msg,
            text=message,
            font=("Segoe UI", 12),
            text_color=ModernTheme.TEXT_PRIMARY,
            wraplength=400,
            justify="left"
        ).pack(pady=(0, 20), padx=20)
        
        ctk.CTkButton(
            msg,
            text="OK",
            command=msg.destroy,
            fg_color=color,
            hover_color=hover_color,
            font=("Segoe UI", 12, "bold"),
            width=100
        ).pack(pady=(0, 20))

class DataProcessor:
    """Processador de dados do arquivo Excel"""
    
    @staticmethod
    def validate_file_data(data: pd.DataFrame) -> Tuple[bool, List[str]]:
        missing_cols = [col for col in AppConstants.REQUIRED_COLUMNS if col not in data.columns]
        return len(missing_cols) == 0, missing_cols
    
    @staticmethod
    def clean_field_value(value: Any) -> str:
        if pd.isna(value) or str(value).lower() in ['nan', 'none', '']:
            return ""
        return str(value).strip()
    
    @staticmethod
    def process_file_data(data: pd.DataFrame) -> Tuple[Dict[str, List[InconsistencyItem]], int]:
        total_geral = len(data)
        data_dict = {}
        
        for _, row in data.iterrows():
            tipo = str(row['Tipo da Ficha']).strip()
            uuid_full = str(row['UUID']).strip()
            uuid = uuid_full.split('-')[-1] if '-' in uuid_full else uuid_full
            
            item = InconsistencyItem(
                uuid=uuid,
                business_rules=DataProcessor.clean_field_value(row['Validações de Regras Negócio']),
                mandatory_fields=DataProcessor.clean_field_value(row['Validações de Campos Obrigatórios']),
                structural_errors=DataProcessor.clean_field_value(row['Erros Estruturais'])
            )
            
            data_dict.setdefault(tipo, []).append(item)
        
        return data_dict, total_geral

class InconsistenciaApp(ctk.CTk):
    def __init__(self):
        super().__init__()
        
        # Inicializar gerenciadores
        self.config_manager = ConfigManager(AppConstants.CONFIG_FILE)
        self.executor = ThreadPoolExecutor(max_workers=2)
        
        # Estado da Interface
        self.interface_expanded = False
        
        self._setup_window()
        self._init_variables()
        self._create_widgets()
        self._setup_keyboard_shortcuts()
        self._load_recent_files_menu()
        
        # Aplicar configurações salvas
        self._apply_saved_config()
        
        logging.info("Aplicacao iniciada com sucesso")

    def _setup_window(self) -> None:
        if os.path.exists(AppConstants.ICON_PATH):
            try:
                self.iconbitmap(AppConstants.ICON_PATH)
            except Exception as e:
                logging.warning(f"Não foi possível carregar o ícone: {e}")

        self.title(f"{AppConstants.TITLE}")

        # Calcular tamanho dinâmico da janela baseado no tamanho da tela
        screen_width = self.winfo_screenwidth()
        screen_height = self.winfo_screenheight()

        # Calcular fator de escala baseado na resolução da tela (referência: 1920x1080)
        base_width = 1920
        base_height = 1080
        scale_x = screen_width / base_width
        scale_y = screen_height / base_height
        self.scale_factor = min(scale_x, scale_y)
        self.scale_factor = max(self.scale_factor, 0.7)  # Mínimo 70% para evitar elementos muito pequenos

        # Aplicar escala personalizada do usuário
        user_scale = self.config_manager.config.get('scale_factor', 1.0)
        self.scale_factor *= user_scale
        self.scale_factor = max(self.scale_factor, 0.5)  # Mínimo absoluto 50%
        self.scale_factor = min(self.scale_factor, 2.0)  # Máximo absoluto 200%

        # Usar 80% da tela para melhor adaptação
        width = int(screen_width * 0.8)
        height = int(screen_height * 0.8)

        # Limitar tamanho máximo para evitar janelas muito grandes
        max_width = 1400
        max_height = 900
        width = min(width, max_width)
        height = min(height, max_height)

        # Garantir tamanho mínimo
        width = max(width, AppConstants.MIN_SIZE[0])
        height = max(height, AppConstants.MIN_SIZE[1])

        # Centralizar a janela na tela
        x = (screen_width - width) // 2
        y = (screen_height - height) // 2

        # Verificar se há um tamanho salvo personalizado
        last_size = self.config_manager.config.get('last_window_size')
        if last_size and last_size != AppConstants.WINDOW_SIZE:
            # Usar tamanho salvo se for personalizado
            self.geometry(last_size)
        else:
            # Usar tamanho calculado dinamicamente
            self.geometry(f"{width}x{height}+{x}+{y}")
            # Salvar o tamanho calculado para futuras execuções
            self.config_manager.config['last_window_size'] = f"{width}x{height}+{x}+{y}"
            self.config_manager.save_config()

        self.minsize(*AppConstants.MIN_SIZE)
        self.resizable(True, True)
        self.configure(fg_color=ModernTheme.BACKGROUND)
        self.protocol("WM_DELETE_WINDOW", self._on_closing)

    def _init_variables(self) -> None:
        self.data_dict: Dict[str, List[InconsistencyItem]] = {}
        self.current_index: int = 0
        self.items: List[InconsistencyItem] = []
        self.total_geral: int = 0
        self.filtro_atual: Optional[str] = None
        self.current_file_path: Optional[str] = None
        self._inconsistencias_originais: List[str] = []
        self._loading = False
        self.tipo_ficha_selecionado: Optional[str] = None
        self.tipos_ficha_marcados: set = set()  # Para os botões verdes (double-click)

        # Variáveis do Dropdown Personalizado
        self.filtro_temp_selecionado: str = "(nenhum filtro)"
        self.dropdown_window: Optional[ctk.CTkToplevel] = None

        self.MARKER = "➡ "

    def _get_scaled_font(self, font_family: str, base_size: int, style: str = "") -> tuple:
        """Retorna uma tupla de fonte escalada baseada no scale_factor"""
        scaled_size = int(base_size * self.scale_factor)
        scaled_size = max(scaled_size, 8)  # Tamanho mínimo de 8px
        if style:
            return (font_family, scaled_size, style)
        return (font_family, scaled_size)

    def _get_scaled_size(self, base_size: int) -> int:
        """Retorna um tamanho escalado baseado no scale_factor"""
        scaled_size = int(base_size * self.scale_factor)
        return max(scaled_size, 20)  # Tamanho mínimo de 20px

    def _create_widgets(self) -> None:
        """Cria os widgets com organização para o estado inicial centralizado"""
        
        # Container principal com scroll
        self.scroll_container = ctk.CTkScrollableFrame(self, fg_color="transparent")
        self.scroll_container.pack(fill="both", expand=True, padx=20, pady=20)
        
        # 1. Container Inicial (Topo: Cabeçalho + Arquivo)
        self.top_wrapper = ctk.CTkFrame(self.scroll_container, fg_color="transparent")
        self.top_wrapper.pack(fill="x", expand=True)
        
        self._create_header(self.top_wrapper)
        self._create_file_section(self.top_wrapper)
        
        # 2. Wrappers para o restante do conteúdo (inicialmente ocultos)
        self.filters_wrapper = ctk.CTkFrame(self.scroll_container, fg_color="transparent")
        self._create_filter_section(self.filters_wrapper)
        
        self.details_wrapper = ctk.CTkFrame(self.scroll_container, fg_color="transparent")
        
        content_nav_container = ctk.CTkFrame(self.details_wrapper, fg_color="transparent")
        content_nav_container.pack(fill="both", expand=True, pady=(0, 20))
        self._create_content_section(content_nav_container)
        self._create_navigation_section(content_nav_container)
        
        self.footer_wrapper = ctk.CTkFrame(self.scroll_container, fg_color="transparent")
        self._create_footer(self.footer_wrapper)

    def _animate_interface_reveal(self) -> None:
        """Realiza a animação de transição para a interface completa"""
        if self.interface_expanded:
            return
            
        self.interface_expanded = True
        
        # 1. Mover o Topo para cima (remove expand=True para parar de centralizar)
        self.top_wrapper.pack_configure(expand=False, pady=(0, 20))
        
        # 2. Exibir sequencialmente os outros componentes (efeito cascata)
        delay = 100
        self.after(delay, lambda: self.filters_wrapper.pack(fill="x", pady=(0, 20)))
        self.after(delay * 2, lambda: self.details_wrapper.pack(fill="both", expand=True))
        self.after(delay * 3, lambda: self.footer_wrapper.pack(fill="x"))
        self.after(delay * 4, lambda: self.scroll_container._parent_canvas.yview_moveto(0))

    def _create_header(self, parent) -> None:
        header_frame = ctk.CTkFrame(parent, fg_color="transparent")
        header_frame.pack(fill="x", pady=(0, 30))

        # Usar grid para posicionar título à esquerda e botão à direita
        header_frame.grid_columnconfigure(0, weight=1)
        header_frame.grid_columnconfigure(1, weight=0)

        title_container = ctk.CTkFrame(header_frame, fg_color="transparent")
        title_container.grid(row=0, column=0, sticky="w")

        title_label = ctk.CTkLabel(
            title_container,
            text=f"{AppConstants.TITLE}",
            font=self._get_scaled_font("Segoe UI", 42, "bold"),
            text_color=ModernTheme.TEXT_PRIMARY
        )
        title_label.pack(anchor="w")

        self.subtitle_label = ctk.CTkLabel(
            title_container,
            text="Carregue um arquivo Excel para começar",
            font=self._get_scaled_font("Segoe UI", 14),
            text_color=ModernTheme.TEXT_SECONDARY
        )
        self.subtitle_label.pack(anchor="w", pady=(5, 0))

        # Botão de configurações no canto superior direito
        settings_button = ctk.CTkButton(
            header_frame,
            text="⚙️",
            command=self._open_settings,
            fg_color=ModernTheme.SECONDARY,
            hover_color=ModernTheme.SECONDARY_HOVER,
            font=self._get_scaled_font("Segoe UI", 16),
            height=self._get_scaled_size(35),
            width=self._get_scaled_size(35),
            corner_radius=8
        )
        settings_button.grid(row=0, column=1, sticky="e", padx=(10, 0))

    def _create_file_section(self, parent) -> None:
        file_section = ctk.CTkFrame(parent, fg_color=ModernTheme.SURFACE, corner_radius=12)
        file_section.pack(fill="x", pady=(0, 20))

        section_header = ctk.CTkFrame(file_section, fg_color="transparent")
        section_header.pack(fill="x", padx=20, pady=(20, 10))

        section_title = ctk.CTkLabel(
            section_header,
            text="📁 Gerenciamento de Arquivo",
            font=self._get_scaled_font("Segoe UI", 16, "bold"),
            text_color=ModernTheme.TEXT_PRIMARY,
            anchor="w"
        )
        section_title.pack(side="left")

        self.recent_files_button = ctk.CTkButton(
            section_header,
            text="📋 Recentes",
            command=self._show_recent_files,
            fg_color=ModernTheme.ACCENT,
            hover_color=ModernTheme.ACCENT_HOVER,
            font=self._get_scaled_font("Segoe UI", 12, "bold"),
            height=self._get_scaled_size(30),
            width=self._get_scaled_size(100),
            corner_radius=6
        )
        self.recent_files_button.pack(side="right")

        button_frame = ctk.CTkFrame(file_section, fg_color="transparent")
        button_frame.pack(fill="x", padx=20, pady=(0, 20))

        self.load_button = ctk.CTkButton(
            button_frame,
            text="📂 Carregar Arquivo",
            command=self._load_file_async,
            fg_color=ModernTheme.PRIMARY,
            hover_color=ModernTheme.PRIMARY_HOVER,
            font=self._get_scaled_font("Segoe UI", 14, "bold"),
            height=self._get_scaled_size(40),
            corner_radius=8
        )
        self.load_button.pack(side="left", padx=(0, 10))

        self.reload_button = ctk.CTkButton(
            button_frame,
            text="🔄 Recarregar",
            command=self._reload_file_async,
            fg_color=ModernTheme.WARNING,
            hover_color=ModernTheme.WARNING_HOVER,
            font=self._get_scaled_font("Segoe UI", 14, "bold"),
            height=self._get_scaled_size(40),
            corner_radius=8,
            state="disabled"
        )
        self.reload_button.pack(side="left", padx=(0, 10))

        self.progress_bar = ctk.CTkProgressBar(
            button_frame,
            width=self._get_scaled_size(200),
            height=self._get_scaled_size(10),
            progress_color=ModernTheme.PRIMARY
        )
        self.progress_bar.pack(side="left", padx=(10, 0))
        self.progress_bar.pack_forget()

        self.file_status = ctk.CTkFrame(button_frame, fg_color=ModernTheme.SURFACE_LIGHT, corner_radius=8)
        self.file_status.pack(side="right", fill="x", expand=True, padx=(10, 0))

        self.file_label = ctk.CTkLabel(
            self.file_status,
            text="Nenhum arquivo carregado",
            font=self._get_scaled_font("Segoe UI", 12),
            text_color=ModernTheme.TEXT_SECONDARY
        )
        self.file_label.pack(padx=15, pady=10)

    def _get_icon_for_ficha_type(self, tipo: str) -> str:
        tipo_lower = tipo.lower()
        if "visita domiciliar" in tipo_lower: return "📍"
        elif "cadastro individual" in tipo_lower: return "👤"
        elif "atendimento individual" in tipo_lower: return "🩺"
        elif "cadastro domiciliar" in tipo_lower: return "🏠"
        elif "procedimentos" in tipo_lower: return "💉"
        elif "atendimento odontológico" in tipo_lower: return "🦷"
        elif "atividade coletiva" in tipo_lower: return "👥"
        elif "consumo alimentar" in tipo_lower: return "🍎"
        else: return "📄"

    def _on_ficha_button_click(self, tipo: str, btn_struct: dict) -> None:
        """Callback ao clicar em um card de tipo de ficha"""
        # Fechar dropdown se estiver aberto
        self._close_dropdown()

        self.tipo_ficha_selecionado = tipo

        # 1. Resetar visual de TODOS os botões (exceto os marcados em verde)
        for item in self.ficha_buttons:
            if item["tipo"] in self.tipos_ficha_marcados:
                # Manter o verde se for um dos marcados
                item["frame"].configure(fg_color=ModernTheme.SUCCESS)
                item["icon"].configure(text_color=ModernTheme.TEXT_PRIMARY)
                item["text"].configure(text_color=ModernTheme.TEXT_PRIMARY)
            else:
                item["frame"].configure(fg_color=ModernTheme.SURFACE_LIGHT)
                item["icon"].configure(text_color=ModernTheme.TEXT_SECONDARY)
                item["text"].configure(text_color=ModernTheme.TEXT_SECONDARY)

        # 2. Destacar o botão CLICADO com azul (ou verde se for um dos marcados)
        if tipo in self.tipos_ficha_marcados:
            btn_struct["frame"].configure(fg_color=ModernTheme.SUCCESS)
        else:
            btn_struct["frame"].configure(fg_color=ModernTheme.PRIMARY)
        btn_struct["icon"].configure(text_color=ModernTheme.TEXT_PRIMARY)
        btn_struct["text"].configure(text_color=ModernTheme.TEXT_PRIMARY)

        self.select_ficha(tipo)

    def _on_ficha_button_double_click(self, tipo: str, btn_struct: dict) -> None:
        """Callback ao dar double-click em um card de tipo de ficha"""
        if tipo in self.tipos_ficha_marcados:
            # Se já está marcado, desmarcar (remover verde)
            self.tipos_ficha_marcados.remove(tipo)
        else:
            # Marcar com verde
            self.tipos_ficha_marcados.add(tipo)

        # Aplicar a seleção atual novamente
        if self.tipo_ficha_selecionado:
            self._on_ficha_button_click(self.tipo_ficha_selecionado, self._get_button_struct(self.tipo_ficha_selecionado))

    def _get_button_struct(self, tipo: str) -> dict:
        """Retorna o struct do botão para o tipo especificado"""
        for item in self.ficha_buttons:
            if item["tipo"] == tipo:
                return item
        return None

    def _create_ficha_buttons(self, tipos: List[str]) -> None:
        """Cria cards personalizados para seleção de tipo de ficha"""
        if hasattr(self, 'ficha_buttons_frame'):
            self.ficha_buttons_frame.destroy()
        
        self.ficha_buttons_frame = ctk.CTkFrame(self.ficha_frame, fg_color="transparent")
        self.ficha_buttons_frame.pack(fill="x", pady=(0, 5))
        
        self.ficha_buttons = []
        
        self.ficha_buttons_frame.update()
        available_width = self.ficha_buttons_frame.winfo_width()
        if available_width <= 1: available_width = 600
        
        for tipo in tipos:
            icon = self._get_icon_for_ficha_type(tipo)
            display_name = tipo.split("CDS ")[-1] if "CDS " in tipo else tipo
            
            words = display_name.split()
            lines = []
            current_line = []
            for word in words:
                current_line.append(word)
                if len(" ".join(current_line)) > 12:
                    if len(current_line) > 1:
                        current_line.pop()
                        lines.append(" ".join(current_line))
                        current_line = [word]
                    else:
                        lines.append(word)
                        current_line = []
            if current_line: lines.append(" ".join(current_line))
            formatted_name = "\n".join(lines)
            
            # --- CRIAÇÃO DO CARD (FRAME) ---
            card_frame = ctk.CTkFrame(
                self.ficha_buttons_frame,
                fg_color=ModernTheme.SURFACE_LIGHT,
                corner_radius=8,
                cursor="hand2"
            )
            card_frame.pack(side="left", padx=5, pady=5, expand=True, fill="both")
            
            # --- ÍCONE GRANDE ---
            icon_label = ctk.CTkLabel(
                card_frame,
                text=icon,
                font=self._get_scaled_font("Segoe UI", 32), # Ícone grande
                text_color=ModernTheme.TEXT_SECONDARY
            )
            icon_label.pack(pady=(10, 0), padx=5)

            # --- TEXTO PEQUENO ---
            text_label = ctk.CTkLabel(
                card_frame,
                text=formatted_name,
                font=self._get_scaled_font("Segoe UI", 12, "bold"),
                text_color=ModernTheme.TEXT_SECONDARY
            )
            text_label.pack(pady=(2, 10), padx=5)
            
            btn_struct = {
                "frame": card_frame,
                "icon": icon_label,
                "text": text_label,
                "tipo": tipo
            }
            self.ficha_buttons.append(btn_struct)
            
            # --- EVENTOS ---
            def on_click(e, t=tipo, s=btn_struct):
                self._on_ficha_button_click(t, s)

            def on_double_click(e, t=tipo, s=btn_struct):
                self._on_ficha_button_double_click(t, s)

            def on_enter(e, s=btn_struct):
                if self.tipo_ficha_selecionado != s["tipo"] and s["tipo"] not in self.tipos_ficha_marcados:
                    s["frame"].configure(fg_color=ModernTheme.PRIMARY_HOVER)

            def on_leave(e, s=btn_struct):
                if self.tipo_ficha_selecionado != s["tipo"] and s["tipo"] not in self.tipos_ficha_marcados:
                    s["frame"].configure(fg_color=ModernTheme.SURFACE_LIGHT)

            for widget in [card_frame, icon_label, text_label]:
                widget.bind("<Button-1>", on_click)
                widget.bind("<Double-Button-1>", on_double_click)
                widget.bind("<Enter>", on_enter)
                widget.bind("<Leave>", on_leave)

    def _create_filter_section(self, parent) -> None:
        filter_section = ctk.CTkFrame(parent, fg_color=ModernTheme.SURFACE, corner_radius=12)
        filter_section.pack(fill="x", pady=(0, 20))

        section_header = ctk.CTkFrame(filter_section, fg_color="transparent")
        section_header.pack(fill="x", padx=20, pady=(20, 15))

        section_title = ctk.CTkLabel(
            section_header,
            text="🔍 Filtros",
            font=self._get_scaled_font("Segoe UI", 16, "bold"),
            text_color=ModernTheme.TEXT_PRIMARY,
            anchor="w"
        )
        section_title.pack(side="left")

        self.clear_filter_button = ctk.CTkButton(
            section_header,
            text="🗑️ Limpar",
            command=self._clear_filters,
            fg_color=ModernTheme.SECONDARY,
            hover_color=ModernTheme.SECONDARY_HOVER,
            font=self._get_scaled_font("Segoe UI", 12, "bold"),
            height=self._get_scaled_size(30),
            width=self._get_scaled_size(80),
            corner_radius=6
        )
        self.clear_filter_button.pack(side="right")

        filter_grid = ctk.CTkFrame(filter_section, fg_color="transparent")
        filter_grid.pack(fill="x", padx=20, pady=(0, 20))

        filter_grid.grid_columnconfigure(0, weight=1)

        self.ficha_frame = ctk.CTkFrame(filter_grid, fg_color="transparent")
        self.ficha_frame.grid(row=0, column=0, sticky="ew", padx=(0, 0), pady=(0, 15))

        ctk.CTkLabel(
            self.ficha_frame,
            text="Tipo de Ficha:",
            font=self._get_scaled_font("Segoe UI", 12, "bold"),
            text_color=ModernTheme.TEXT_PRIMARY,
            anchor="w"
        ).pack(fill="x", pady=(0, 5))

        self.ficha_buttons_frame = ctk.CTkFrame(self.ficha_frame, fg_color="transparent")
        self.ficha_buttons_frame.pack(fill="x", pady=(0, 5))
        self.ficha_buttons = []

        inconsist_frame = ctk.CTkFrame(filter_grid, fg_color="transparent")
        inconsist_frame.grid(row=1, column=0, sticky="ew", padx=(0, 0))

        ctk.CTkLabel(
            inconsist_frame,
            text="Filtro de Inconsistência:",
            font=self._get_scaled_font("Segoe UI", 12, "bold"),
            text_color=ModernTheme.TEXT_PRIMARY,
            anchor="w"
        ).pack(fill="x", pady=(0, 5))

        # Botão Dropdown Personalizado
        self.btn_select_filter = ctk.CTkButton(
            inconsist_frame,
            text="(nenhum filtro) ▼",
            command=self._toggle_filter_dropdown,
            fg_color=ModernTheme.ACCENT,
            hover_color=ModernTheme.ACCENT_HOVER,
            font=self._get_scaled_font("Segoe UI", 12),
            height=self._get_scaled_size(35),
            anchor="w",
            corner_radius=8
        )
        self.btn_select_filter.pack(fill="x", expand=True)

        apply_frame = ctk.CTkFrame(filter_section, fg_color="transparent")
        apply_frame.pack(fill="x", padx=20, pady=(0, 20))

        self.filter_button = ctk.CTkButton(
            apply_frame,
            text="Aplicar Filtro",
            command=self.apply_filter,
            fg_color=ModernTheme.WARNING,
            hover_color=ModernTheme.WARNING_HOVER,
            font=self._get_scaled_font("Segoe UI", 14, "bold"),
            height=self._get_scaled_size(40),
            corner_radius=8,
            width=self._get_scaled_size(200)
        )
        self.filter_button.pack()

    def _close_dropdown(self) -> None:
        """Fecha o dropdown se estiver aberto"""
        if self.dropdown_window is not None:
            try:
                self.dropdown_window.destroy()
            except:
                pass
            self.dropdown_window = None
            # Unbind scroll events from main window
            self.unbind("<MouseWheel>")
            self.unbind("<Button-4>")
            self.unbind("<Button-5>")

    def _toggle_filter_dropdown(self) -> None:
        """Abre ou fecha o menu dropdown personalizado"""
        if self.dropdown_window is not None:
            try:
                self.dropdown_window.destroy()
            except:
                pass
            self.dropdown_window = None
            return

        if not hasattr(self, '_inconsistencias_visiveis') or not self._inconsistencias_visiveis:
            return

        root_x = self.btn_select_filter.winfo_rootx()
        root_y = self.btn_select_filter.winfo_rooty()
        btn_height = self.btn_select_filter.winfo_height()
        btn_width = self.btn_select_filter.winfo_width()

        screen_height = self.winfo_screenheight()
        dropdown_y = root_y + btn_height + 5

        desired_height = 300
        space_below = screen_height - dropdown_y - 20
        final_height = min(desired_height, space_below)

        if final_height < 100: final_height = 100

        self.dropdown_window = ctk.CTkToplevel(self)
        self.dropdown_window.wm_overrideredirect(True)
        self.dropdown_window.geometry(f"{btn_width}x{final_height}+{root_x}+{dropdown_y}")
        self.dropdown_window.lift()
        self.dropdown_window.attributes('-topmost', True)

        # Bind scroll events to the main window to close dropdown when scrolling outside
        self.bind("<MouseWheel>", lambda e: self._close_dropdown())
        self.bind("<Button-4>", lambda e: self._close_dropdown())
        self.bind("<Button-5>", lambda e: self._close_dropdown())

        scroll_frame = ctk.CTkScrollableFrame(
            self.dropdown_window,
            fg_color=ModernTheme.SURFACE_LIGHT,
            corner_radius=8
        )
        scroll_frame.pack(fill="both", expand=True)

        for visual_name in self._inconsistencias_visiveis:
            clean_name = visual_name.replace("\n", " ")
            is_selected = (clean_name == self.filtro_temp_selecionado)

            btn_color = ModernTheme.PRIMARY if is_selected else "transparent"
            text_color = ModernTheme.TEXT_PRIMARY if is_selected else ModernTheme.TEXT_SECONDARY

            btn = ctk.CTkButton(
                scroll_frame,
                text=visual_name,
                anchor="w",
                fg_color=btn_color,
                text_color=text_color,
                hover_color=ModernTheme.PRIMARY_HOVER,
                height=30,
                font=("Segoe UI", 12),
                command=lambda v=clean_name: self._select_filter_option(v)
            )
            btn.pack(fill="x", pady=1)

    def _select_filter_option(self, visual_name: str) -> None:
        """Callback ao selecionar um item do dropdown"""
        self.filtro_temp_selecionado = visual_name
        
        btn_width = self.btn_select_filter.winfo_width()
        
        if btn_width > 1:
            max_chars = int((btn_width - 50) / 6.0)
        else:
            max_chars = 200 

        display_text = visual_name
        if len(display_text) > max_chars:
            display_text = display_text[:max_chars-3] + "..."
            
        self.btn_select_filter.configure(text=f"{display_text} ▼")
        
        if self.dropdown_window:
            self.dropdown_window.destroy()
            self.dropdown_window = None

    def _create_content_section(self, parent) -> None:
        content_section = ctk.CTkFrame(parent, fg_color=ModernTheme.SURFACE, corner_radius=12)
        content_section.pack(side="left", fill="both", expand=True, padx=(0, 10))

        content_header = ctk.CTkFrame(content_section, fg_color="transparent")
        content_header.pack(fill="x", padx=20, pady=(20, 15))

        section_title = ctk.CTkLabel(
            content_header,
            text="📋 Detalhes",
            font=self._get_scaled_font("Segoe UI", 16, "bold"),
            text_color=ModernTheme.TEXT_PRIMARY,
            anchor="w"
        )
        section_title.pack(side="left")

        action_frame = ctk.CTkFrame(content_header, fg_color="transparent")
        action_frame.pack(side="right")

        self.export_button = ctk.CTkButton(
            action_frame,
            text="📤 Exportar",
            command=self._export_current_view,
            fg_color=ModernTheme.ACCENT,
            hover_color=ModernTheme.ACCENT_HOVER,
            font=self._get_scaled_font("Segoe UI", 12, "bold"),
            height=self._get_scaled_size(35),
            corner_radius=6,
            width=self._get_scaled_size(100)
        )
        self.export_button.pack(side="left", padx=(0, 10))

        self.copy_button = ctk.CTkButton(
            action_frame,
            text="📋 Copiar UUID",
            command=self.copy_uuid,
            fg_color=ModernTheme.SUCCESS,
            hover_color=ModernTheme.SUCCESS_HOVER,
            font=self._get_scaled_font("Segoe UI", 12, "bold"),
            height=self._get_scaled_size(35),
            corner_radius=6,
            width=self._get_scaled_size(120)
        )
        self.copy_button.pack(side="left")

        text_container = ctk.CTkFrame(content_section, fg_color="transparent")
        text_container.pack(fill="both", expand=True, padx=20, pady=(0, 20))

        self.info_box = ctk.CTkTextbox(
            text_container,
            wrap="word",
            font=self._get_scaled_font("Consolas", 13),
            fg_color=ModernTheme.SURFACE_LIGHT,
            text_color=ModernTheme.TEXT_PRIMARY,
            border_color=ModernTheme.BORDER,
            border_width=1,
            corner_radius=8,
            height=self._get_scaled_size(300)
        )
        self.info_box.pack(fill="both", expand=True)
        self.info_box.bind("<MouseWheel>", self._on_textbox_scroll)
        self.info_box.bind("<Button-4>", self._on_textbox_scroll)
        self.info_box.bind("<Button-5>", self._on_textbox_scroll)

    def _create_navigation_section(self, parent) -> None:
        nav_section = ctk.CTkFrame(parent, fg_color=ModernTheme.SURFACE, corner_radius=12, width=200)
        nav_section.pack(side="right", fill="both", padx=(10, 0))
        
        title = ctk.CTkLabel(
            nav_section,
            text="🧭 Navegação",
            font=("Segoe UI", 14, "bold"),
            text_color=ModernTheme.TEXT_PRIMARY
        )
        title.pack(padx=15, pady=(15, 10))
        
        counter_frame = ctk.CTkFrame(nav_section, fg_color="transparent")
        counter_frame.pack(fill="x", padx=15, pady=(0, 15))
        
        self.counter_label = ctk.CTkLabel(
            counter_frame,
            text="",
            font=("Segoe UI", 12, "bold"),
            text_color=ModernTheme.TEXT_PRIMARY
        )
        self.counter_label.pack()
        
        buttons_frame = ctk.CTkFrame(nav_section, fg_color="transparent")
        buttons_frame.pack(fill="x", padx=15, pady=(0, 10))
        
        self.prev_button = ctk.CTkButton(
            buttons_frame,
            text="⇦",
            command=self.show_previous,
            fg_color=ModernTheme.SECONDARY,
            hover_color=ModernTheme.SECONDARY_HOVER,
            font=("Segoe UI", 24),
            height=40,
            corner_radius=8,
            width=45
        )
        self.prev_button.pack(side="left", fill="both", expand=True, padx=(0, 5))
        
        self.next_button = ctk.CTkButton(
            buttons_frame,
            text="⇨",
            command=self.show_next,
            fg_color=ModernTheme.SECONDARY,
            hover_color=ModernTheme.SECONDARY_HOVER,
            font=("Segoe UI", 24),
            height=40,
            corner_radius=8,
            width=45
        )
        self.next_button.pack(side="left", fill="both", expand=True)
        
        goto_label = ctk.CTkLabel(
            nav_section,
            text="Ir para número:",
            font=("Segoe UI", 11),
            text_color=ModernTheme.TEXT_SECONDARY
        )
        goto_label.pack(fill="x", padx=15, pady=(10, 5))
        
        goto_frame = ctk.CTkFrame(nav_section, fg_color="transparent")
        goto_frame.pack(fill="x", padx=15, pady=(0, 15))
        
        self.goto_entry = ctk.CTkEntry(
            goto_frame,
            placeholder_text="Nº",
            font=("Segoe UI", 11),
            height=35
        )
        self.goto_entry.pack(side="left", fill="x", expand=True, padx=(0, 5))
        self.goto_entry.bind("<Return>", self._goto_item)
        
        self.goto_button = ctk.CTkButton(
            goto_frame,
            text="Ir",
            command=self._goto_item,
            fg_color=ModernTheme.PRIMARY,
            hover_color=ModernTheme.PRIMARY_HOVER,
            font=("Segoe UI", 11, "bold"),
            height=35,
            width=50
        )
        self.goto_button.pack(side="left")

    def _create_footer(self, parent) -> None:
        footer = ctk.CTkFrame(parent, fg_color="transparent")
        footer.pack(fill="x")

        shortcuts_label = ctk.CTkLabel(
            footer,
            text="💡 Atalhos: Ctrl+O (Abrir) | Ctrl+R (Recarregar) | ←/→ (Navegar) | Ctrl+E (Exportar)",
            font=self._get_scaled_font("Segoe UI", 10),
            text_color=ModernTheme.TEXT_SECONDARY
        )
        shortcuts_label.pack()

    def _setup_keyboard_shortcuts(self) -> None:
        self.bind('<Control-o>', lambda e: self._load_file_async())
        self.bind('<Control-r>', lambda e: self._reload_file_async())
        self.bind('<Control-e>', lambda e: self._export_current_view())
        self.bind('<Left>', lambda e: self.show_previous())
        self.bind('<Right>', lambda e: self.show_next())
        self.bind('<Up>', lambda e: self.show_previous())
        self.bind('<Down>', lambda e: self.show_next())
        self.bind('<F5>', lambda e: self._reload_file_async())
        self.focus_set()

    def _on_textbox_scroll(self, event) -> str:
        textbox_widget = self.info_box
        try:
            if event.num == 5 or event.delta < 0:
                textbox_widget.yview_scroll(3, "units")
            elif event.num == 4 or event.delta > 0:
                textbox_widget.yview_scroll(-3, "units")
            return "break"
        except Exception:
            return

    def _load_recent_files_menu(self) -> None:
        pass

    def _apply_saved_config(self) -> None:
        pass

    def _open_settings(self) -> None:
        """Abre a janela de configurações"""
        settings_window = ctk.CTkToplevel(self)
        settings_window.title("Configurações")
        settings_window.geometry("400x300")
        settings_window.configure(fg_color=ModernTheme.SURFACE)
        settings_window.resizable(False, False)
        settings_window.transient(self)
        settings_window.grab_set()
        settings_window.update_idletasks()

        # Centralizar na janela principal
        parent_x = self.winfo_x()
        parent_y = self.winfo_y()
        parent_width = self.winfo_width()
        parent_height = self.winfo_height()

        x = parent_x + (parent_width // 2) - (400 // 2)
        y = parent_y + (parent_height // 2) - (300 // 2)
        settings_window.geometry(f"400x300+{x}+{y}")
        settings_window.lift()
        settings_window.focus()

        # Título
        ctk.CTkLabel(
            settings_window,
            text="⚙️ Configurações",
            font=("Segoe UI", 18, "bold"),
            text_color=ModernTheme.TEXT_PRIMARY
        ).pack(pady=(20, 15))

        # Frame para configurações
        settings_frame = ctk.CTkFrame(settings_window, fg_color="transparent")
        settings_frame.pack(fill="both", expand=True, padx=20, pady=(0, 20))

        # Controle de escala
        scale_label = ctk.CTkLabel(
            settings_frame,
            text="Escala da Interface:",
            font=("Segoe UI", 14, "bold"),
            text_color=ModernTheme.TEXT_PRIMARY,
            anchor="w"
        )
        scale_label.pack(fill="x", pady=(0, 10))

        # Slider para escala
        current_scale = self.config_manager.config.get('scale_factor', 1.0)
        scale_var = ctk.DoubleVar(value=current_scale)

        scale_value_label = ctk.CTkLabel(
            settings_frame,
            text=f"{current_scale:.1f}x",
            font=("Segoe UI", 12),
            text_color=ModernTheme.TEXT_SECONDARY
        )
        scale_value_label.pack(pady=(0, 10))

        scale_slider = ctk.CTkSlider(
            settings_frame,
            from_=0.5,
            to=2.0,
            number_of_steps=15,
            variable=scale_var,
            command=lambda v: self._on_scale_change(scale_var, scale_value_label)
        )
        scale_slider.pack(fill="x", pady=(0, 10))

        # Botão salvar
        save_button = ctk.CTkButton(
            settings_frame,
            text="💾 Salvar e Reiniciar",
            command=lambda: self._save_scale(scale_var.get(), settings_window),
            fg_color=ModernTheme.SUCCESS,
            hover_color=ModernTheme.SUCCESS_HOVER,
            font=("Segoe UI", 14, "bold"),
            height=40
        )
        save_button.pack(pady=(10, 0))

    def _on_scale_change(self, scale_var, label) -> None:
        """Atualiza o label quando o slider muda"""
        value = scale_var.get()
        label.configure(text=f"{value:.1f}x")

    def _save_scale(self, new_scale: float, window) -> None:
        """Salva a nova escala e reinicia a aplicação"""
        self.config_manager.config['scale_factor'] = new_scale
        self.config_manager.save_config()
        window.destroy()

        MessageManager.show_message(
            self, MessageType.INFO, "Configuração Salva",
            "A escala foi salva. Reinicie a aplicação para aplicar as mudanças."
        )

    def _show_recent_files(self) -> None:
        recent_files = self.config_manager.config.get('recent_files', [])
        
        if not recent_files:
            MessageManager.show_message(
                self, MessageType.INFO, "Arquivos Recentes", 
                "Nenhum arquivo recente encontrado."
            )
            return
        
        recent_window = ctk.CTkToplevel(self)
        recent_window.title("Arquivos Recentes")
        recent_window.geometry("500x400")
        recent_window.configure(fg_color=ModernTheme.SURFACE)
        recent_window.transient(self)
        recent_window.grab_set()
        recent_window.update_idletasks()
        
        parent_x = self.winfo_x()
        parent_y = self.winfo_y()
        parent_width = self.winfo_width()
        parent_height = self.winfo_height()
        
        x = parent_x + (parent_width // 2) - (500 // 2)
        y = parent_y + (parent_height // 2) - (400 // 2)
        recent_window.geometry(f"500x400+{x}+{y}")
        recent_window.lift()
        recent_window.focus()
        
        ctk.CTkLabel(
            recent_window,
            text="📋 Arquivos Recentes",
            font=("Segoe UI", 16, "bold"),
            text_color=ModernTheme.TEXT_PRIMARY
        ).pack(pady=20)
        
        scrollable_frame = ctk.CTkScrollableFrame(recent_window)
        scrollable_frame.pack(fill="both", expand=True, padx=20, pady=(0, 20))
        
        for i, file_path in enumerate(recent_files):
            if os.path.exists(file_path):
                file_name = Path(file_path).name
                file_button = ctk.CTkButton(
                    scrollable_frame,
                    text=f"{i+1}. {file_name}",
                    command=lambda fp=file_path: self._load_recent_file(fp, recent_window),
                    fg_color=ModernTheme.PRIMARY,
                    hover_color=ModernTheme.PRIMARY_HOVER,
                    anchor="w",
                    height=40
                )
                file_button.pack(fill="x", pady=5)

    def _load_recent_file(self, file_path: str, window) -> None:
        window.destroy()
        self._load_file_data(file_path)

    def _clear_filters(self) -> None:
        self.filtro_atual = None
        self.filtro_temp_selecionado = "(nenhum filtro)"
        
        # Atualiza o botão personalizado
        if hasattr(self, 'btn_select_filter'):
            self.btn_select_filter.configure(text="(nenhum filtro) ▼")
        
        tipo_atual = self.tipo_ficha_selecionado
        if tipo_atual and tipo_atual != "Escolha o tipo de ficha":
            self.select_ficha(tipo_atual)

    def _goto_item(self, event=None) -> None:
        try:
            item_number = int(self.goto_entry.get())
            if 1 <= item_number <= len(self.items):
                self.current_index = item_number - 1
                self.show_item()
                self.goto_entry.delete(0, "end")
            else:
                MessageManager.show_message(
                    self, MessageType.WARNING, "Número Inválido",
                    f"O número deve estar entre 1 e {len(self.items)}"
                )
        except ValueError:
            MessageManager.show_message(
                self, MessageType.ERROR, "Entrada Inválida",
                "Digite um número válido."
            )

    def _export_current_view(self) -> None:
        if not self.items:
            MessageManager.show_message(
                self, MessageType.WARNING, "Nada para Exportar",
                "Não há dados para exportar."
            )
            return
        
        file_path = filedialog.asksaveasfilename(
            title="Exportar dados",
            defaultextension=".xlsx",
            filetypes=[("Excel files", "*.xlsx"), ("CSV files", "*.csv"), ("Text files", "*.txt")]
        )
        
        if not file_path: return
        
        try:
            if file_path.endswith('.xlsx'): self._export_to_excel(file_path)
            elif file_path.endswith('.csv'): self._export_to_csv(file_path)
            else: self._export_to_text(file_path)
            
            MessageManager.show_message(
                self, MessageType.SUCCESS, "Exportação Concluída",
                f"Dados exportados com sucesso para:\n{file_path}"
            )
        except Exception as e:
            logging.error(f"Erro na exportação: {e}")
            MessageManager.show_message(
                self, MessageType.ERROR, "Erro na Exportação",
                f"Erro ao exportar dados:\n{str(e)}"
            )

    def _export_to_excel(self, file_path: str) -> None:
        data = []
        for item in self.items:
            data.append({
                'UUID': item.uuid,
                'Regras de Negócio': item.business_rules,
                'Campos Obrigatórios': item.mandatory_fields,
                'Erros Estruturais': item.structural_errors
            })
        df = pd.DataFrame(data)
        df.to_excel(file_path, index=False)

    def _export_to_csv(self, file_path: str) -> None:
        data = []
        for item in self.items:
            data.append({
                'UUID': item.uuid,
                'Regras de Negócio': item.business_rules,
                'Campos Obrigatórios': item.mandatory_fields,
                'Erros Estruturais': item.structural_errors
            })
        df = pd.DataFrame(data)
        df.to_csv(file_path, index=False, encoding='utf-8-sig')

    def _export_to_text(self, file_path: str) -> None:
        with open(file_path, 'w', encoding='utf-8') as f:
            for i, item in enumerate(self.items, 1):
                f.write(f"=== Item {i} ===\n")
                f.write(f"UUID: {item.uuid}\n")
                f.write(f"Regras de Negócio: {item.business_rules or 'Sem inconsistências'}\n")
                f.write(f"Campos Obrigatórios: {item.mandatory_fields or 'Sem inconsistências'}\n")
                f.write(f"Erros Estruturais: {item.structural_errors or 'Sem inconsistências'}\n")
                f.write("\n" + "="*50 + "\n\n")

    def _load_file_async(self) -> None:
        if self._loading: return
        
        file_path = filedialog.askopenfilename(
            title="Selecionar arquivo Excel",
            filetypes=[("Arquivos Excel", "*.xlsx"), ("Todos os arquivos", "*.*")]
        )
        if not file_path: return
        
        self._start_loading()
        future = self.executor.submit(self._load_file_data_threaded, file_path)
        self._check_loading_complete(future)

    def _reload_file_async(self) -> None:
        if self._loading: return
        if not self.current_file_path or not os.path.exists(self.current_file_path):
            MessageManager.show_message(
                self, MessageType.ERROR, "Erro de Recarregamento",
                "Nenhum arquivo para recarregar ou arquivo não encontrado."
            )
            return
        self._start_loading()
        future = self.executor.submit(self._load_file_data_threaded, self.current_file_path)
        self._check_loading_complete(future)

    def _start_loading(self) -> None:
        self._loading = True
        self.subtitle_label.configure(text="⏳ Carregando arquivo, aguarde...")
        self.load_button.configure(state="disabled")
        self.reload_button.configure(state="disabled")
        self.progress_bar.pack(side="left", padx=(10, 0))
        self.progress_bar.set(0)
        self._animate_progress_bar()

    def _animate_progress_bar(self) -> None:
        if self._loading:
            current = self.progress_bar.get()
            if current < 0.9: self.progress_bar.set(current + 0.1)
            else: self.progress_bar.set(0.1)
            self.after(200, self._animate_progress_bar)

    def _finish_loading(self, success: bool, message: str = "") -> None:
        self._loading = False
        self.load_button.configure(state="normal")
        self.progress_bar.pack_forget()
        
        if success:
            self.reload_button.configure(state="normal")
            self.subtitle_label.configure(text=message)
        else:
            self.subtitle_label.configure(text="❌ Erro ao carregar arquivo")

    def _check_loading_complete(self, future) -> None:
        if future.done():
            try:
                result = future.result()
                self._process_loading_result(result)
            except Exception as e:
                logging.error(f"Erro no carregamento: {e}")
                self._finish_loading(False)
                MessageManager.show_message(
                    self, MessageType.ERROR, "Erro ao Carregar Arquivo",
                    f"Ocorreu um erro ao processar o arquivo:\n\n{str(e)}"
                )
        else:
            self.after(100, lambda: self._check_loading_complete(future))

    def _load_file_data_threaded(self, file_path: str) -> dict:
        data = pd.read_excel(file_path, engine='openpyxl')
        is_valid, missing_cols = DataProcessor.validate_file_data(data)
        if not is_valid:
            raise ValueError(f"Arquivo inválido. Colunas ausentes: {', '.join(missing_cols)}")
        data_dict, total_geral = DataProcessor.process_file_data(data)
        return {'data_dict': data_dict, 'total_geral': total_geral, 'file_path': file_path}

    def _process_loading_result(self, result: dict) -> None:
        self.data_dict = result['data_dict']
        self.total_geral = result['total_geral']
        self.current_file_path = result['file_path']
        self.config_manager.add_recent_file(self.current_file_path)
        
        tipos_ficha = list(self.data_dict.keys())
        self._create_ficha_buttons(tipos_ficha)
        self.tipo_ficha_selecionado = None
        self.tipos_ficha_marcados.clear()

        # Reset do botão de filtro (CORREÇÃO DO ERRO AQUI)
        self.filtro_temp_selecionado = "(nenhum filtro)"
        if hasattr(self, 'btn_select_filter'):
            self.btn_select_filter.configure(text="(nenhum filtro) ▼")
        
        file_name = Path(self.current_file_path).name
        self.file_label.configure(text=f"✅ {file_name}", text_color=ModernTheme.SUCCESS)
        
        self.current_index = 0
        self.filtro_atual = None
        
        success_message = f"✅ Arquivo carregado com sucesso! ({self.total_geral} fichas)"
        self._finish_loading(True, success_message)
        
        if not self.interface_expanded:
            self._animate_interface_reveal()
        
        self.show_item()
        
        MessageManager.show_message(
            self, MessageType.SUCCESS, "Sucesso!",
            f"Arquivo carregado com sucesso!\n\n📊 Total de fichas: {self.total_geral}\n📁 Tipos de ficha: {len(tipos_ficha)}"
        )

    def _load_file_data(self, file_path: str) -> None:
        self._load_file_data_threaded(file_path)

    def select_ficha(self, tipo: str) -> None:
        if tipo == "Escolha o tipo de ficha": return
        self.filtro_atual = None
        todas_fichas = self.data_dict.get(tipo, [])
        self.items = todas_fichas
        self.current_index = 0
        self.update_inconsistencia_menu(todas_fichas)
        self.show_item()

    def update_inconsistencia_menu(self, fichas: List[InconsistencyItem]) -> None:
        inconsistencias = set()
        for ficha in fichas:
            inconsistencias.update(ficha.get_all_inconsistencies())
        lista_inconsistencias = sorted(inconsistencias)
        self._inconsistencias_originais = ["(nenhum filtro)"] + lista_inconsistencias

        def format_filtro_display(filtro: str) -> str:
            filtro = filtro.strip()
            parts = filtro.split(":", 2)
            if len(parts) >= 3: display = parts[2].strip()
            elif "1:" in filtro: display = filtro.split("1:", 1)[1].strip()
            else: display = filtro
            MAX_LEN = 300
            if len(display) > MAX_LEN: return display[: MAX_LEN - 3].strip() + "..."
            return display

        filtros_formatados = ["(nenhum filtro)"] + [format_filtro_display(f) for f in lista_inconsistencias]
        self._inconsistencias_visiveis = filtros_formatados
        
        self._inconsistencias_map = {}
        for i, (original, visual) in enumerate(zip(self._inconsistencias_originais, self._inconsistencias_visiveis)):
            visual_clean = visual.replace("\n", " ")
            if visual_clean not in self._inconsistencias_map:
                self._inconsistencias_map[visual_clean] = original
            else:
                UNIQUE_SUFFIX = f"\u200B{i}"
                self._inconsistencias_map[visual_clean + UNIQUE_SUFFIX] = original

        # Resetar seleção visual
        self.filtro_temp_selecionado = "(nenhum filtro)"
        if hasattr(self, 'btn_select_filter'):
            self.btn_select_filter.configure(text="(nenhum filtro) ▼")

    def apply_filter(self) -> None:
        tipo = self.tipo_ficha_selecionado
        if not tipo or tipo == "Escolha o tipo de ficha" or not self.data_dict:
            MessageManager.show_message(
                self, MessageType.ERROR, "Filtro Inválido",
                "Primeiro selecione um tipo de ficha para aplicar filtros."
            )
            return
        
        todas_fichas = self.data_dict.get(tipo, [])
        filtro_visivel = self.filtro_temp_selecionado
        clean_filtro_visivel = filtro_visivel.removeprefix(self.MARKER)
        filtro_selecionado = clean_filtro_visivel
        
        if hasattr(self, '_inconsistencias_map'):
            if clean_filtro_visivel in self._inconsistencias_map:
                filtro_selecionado = self._inconsistencias_map[clean_filtro_visivel]
        
        if filtro_selecionado == "(nenhum filtro)":
            self.items = todas_fichas
            self.filtro_atual = None
        else:
            self.items = [ficha for ficha in todas_fichas if ficha.has_inconsistency(filtro_selecionado)]
            self.filtro_atual = filtro_selecionado
        
        self.current_index = 0
        self.show_item()

    def show_item(self) -> None:
        if not self.items:
            self.info_box.delete("1.0", "end")
            self.info_box.insert("end", "📭 Nenhum item disponível.\n\nCarregue um arquivo e selecione um tipo de ficha para começar.")
            self.counter_label.configure(text="")
            self._update_navigation_buttons()
            return
        
        item = self.items[self.current_index]
        texto = self._format_item_text(item)
        
        self.info_box.delete("1.0", "end")
        self.info_box.insert("end", texto)
        
        if self.config_manager.config.get('auto_copy_uuid', True):
            pe.copy(item.uuid)
        
        contador = self._get_counter_text()
        self.counter_label.configure(text=contador)
        self._update_navigation_buttons()

    def _format_item_text(self, item: InconsistencyItem) -> str:
        sections = [
            ("🆔 UUID", item.uuid),
            ("📋 Regras de Negócio", item.business_rules if item.business_rules else "✅ Sem inconsistências"),
            ("📝 Campos Obrigatórios", item.mandatory_fields if item.mandatory_fields else "✅ Sem inconsistências"),
            ("⚠️ Erros Estruturais", item.structural_errors if item.structural_errors else "✅ Sem inconsistências")
        ]

        formatted_sections = []
        for title, content in sections:
            formatted_sections.append(f"{title}")
            formatted_sections.append("━" * 12)
            if content.startswith("✅"): formatted_sections.append(f"{content}")
            else:
                if ";" in content:
                    inconsistencias = [item.strip() for item in content.split(";") if item.strip()]
                    for i, inconsist in enumerate(inconsistencias, 1):
                        formatted_sections.append(f"  {i}. {inconsist}")
                else:
                    formatted_sections.append(f"  • {content}")
            formatted_sections.append("")

        return "\n".join(formatted_sections).rstrip()

    def _get_counter_text(self) -> str:
        if not self.items: return ""
        atual = self.current_index + 1
        total_filtrado = len(self.items)
        restantes = total_filtrado - atual
        return f"📊 Item: {atual}/{total_filtrado} | ⏳ Restantes: {restantes} | 📁 Total geral: {self.total_geral}"

    def _update_navigation_buttons(self) -> None:
        if not self.items:
            self.prev_button.configure(state="disabled")
            self.next_button.configure(state="disabled")
            self.goto_button.configure(state="disabled")
            return
        can_go_prev = self.current_index > 0
        can_go_next = self.current_index < len(self.items) - 1
        self.prev_button.configure(state="normal" if can_go_prev else "disabled", fg_color=ModernTheme.SECONDARY if can_go_prev else ModernTheme.SURFACE_LIGHT)
        self.next_button.configure(state="normal" if can_go_next else "disabled", fg_color=ModernTheme.SECONDARY if can_go_next else ModernTheme.SURFACE_LIGHT)
        self.goto_button.configure(state="normal")

    def copy_uuid(self) -> None:
        if not self.items or self.current_index >= len(self.items):
            MessageManager.show_message(self, MessageType.ERROR, "Erro ao Copiar", "Nenhum UUID disponível para copiar.")
            return
        uuid = self.items[self.current_index].uuid
        pe.copy(uuid)
        if self.config_manager.config.get('show_notifications', True):
            self._show_copy_notification(uuid)

    def _show_copy_notification(self, uuid: str) -> None:
        notification = ctk.CTkToplevel(self)
        notification.title("UUID Copiado")
        notification.geometry("350x150")
        notification.resizable(False, False)
        notification.configure(fg_color=ModernTheme.SUCCESS)
        notification.overrideredirect(True)
        notification.update_idletasks()
        parent_x = self.winfo_x()
        parent_y = self.winfo_y()
        parent_width = self.winfo_width()
        parent_height = self.winfo_height()
        x = parent_x + parent_width - 350 - 20
        y = parent_y + parent_height - 150 - 20
        notification.geometry(f"350x150+{x}+{y}")
        ctk.CTkLabel(notification, text="📋", font=("Segoe UI", 32), text_color=ModernTheme.TEXT_PRIMARY).pack(pady=(20, 5))
        ctk.CTkLabel(notification, text="UUID copiado com sucesso!", font=("Segoe UI", 14, "bold"), text_color=ModernTheme.TEXT_PRIMARY).pack()
        ctk.CTkLabel(notification, text=uuid, font=("Consolas", 12), text_color=ModernTheme.TEXT_PRIMARY).pack(pady=(5, 20))
        notification.after(2000, notification.destroy)

    def show_next(self) -> None:
        if self.current_index < len(self.items) - 1:
            self.current_index += 1
            self.show_item()
        else:
            MessageManager.show_message(self, MessageType.INFO, "Fim da Lista", "Você chegou ao último item da lista.")

    def show_previous(self) -> None:
        if self.current_index > 0:
            self.current_index -= 1
            self.show_item()
        else:
            MessageManager.show_message(self, MessageType.INFO, "Início da Lista", "Você está no primeiro item da lista.")

    def _on_closing(self) -> None:
        self.config_manager.config['last_window_size'] = self.geometry()
        self.config_manager.save_config()
        self.executor.shutdown(wait=False)
        logging.info("Aplicacao encerrada")
        self.destroy()

def main():
    try:
        app = InconsistenciaApp()
        app.mainloop()
    except Exception as e:
        logging.error(f"Erro fatal na aplicacao: {e}")
        messagebox.showerror(
            "Erro Fatal",
            f"Ocorreu um erro fatal na aplicacao:\n\n{str(e)}\n\nA aplicacao será encerrada."
        )

if __name__ == "__main__":
    main()
