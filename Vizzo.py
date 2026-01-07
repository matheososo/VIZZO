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
            'show_notifications': True
        }
        self.config = self.load_config()
    
    def load_config(self) -> dict:
        """Carrega configurações do arquivo"""
        try:
            if os.path.exists(self.config_file):
                with open(self.config_file, 'r', encoding='utf-8') as f:
                    loaded_config = json.load(f)
                    # Merge com configurações padrão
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
        
        # Remove se já existe
        if file_path in recent_files:
            recent_files.remove(file_path)
        
        # Adiciona no início
        recent_files.insert(0, file_path)
        
        # Mantém apenas os últimos N arquivos
        recent_files = recent_files[:AppConstants.MAX_RECENT_FILES]
        
        self.config['recent_files'] = recent_files
        self.save_config()

class MessageManager:
    """Gerenciador de mensagens e notificações"""
    
    @staticmethod
    def show_message(parent, message_type: MessageType, title: str, message: str) -> None:
        """Exibe uma mensagem com estilo baseado no tipo"""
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
        
        # Centralizar na tela
        msg.transient(parent)
        msg.grab_set()
        
        # Ícone e mensagem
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
        """Valida se o arquivo possui as colunas necessárias"""
        missing_cols = [col for col in AppConstants.REQUIRED_COLUMNS if col not in data.columns]
        return len(missing_cols) == 0, missing_cols
    
    @staticmethod
    def clean_field_value(value: Any) -> str:
        """Limpa e padroniza valores dos campos"""
        if pd.isna(value) or str(value).lower() in ['nan', 'none', '']:
            return ""
        return str(value).strip()
    
    @staticmethod
    def process_file_data(data: pd.DataFrame) -> Tuple[Dict[str, List[InconsistencyItem]], int]:
        """Processa os dados do arquivo e retorna o dicionário organizado"""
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
        
        self._setup_window()
        self._init_variables()
        self._create_widgets()
        self._setup_keyboard_shortcuts()
        self._load_recent_files_menu()
        
        # Aplicar configurações salvas
        self._apply_saved_config()
        
        logging.info("Aplicacao iniciada com sucesso")

    def _setup_window(self) -> None:
        """Configura a janela principal"""
        if os.path.exists(AppConstants.ICON_PATH):
            try:
                self.iconbitmap(AppConstants.ICON_PATH)
            except Exception as e:
                logging.warning(f"Não foi possível carregar o ícone: {e}")
        
        self.title(f"{AppConstants.TITLE}")
        
        # Usar tamanho salvo ou padrão
        window_size = self.config_manager.config.get('last_window_size', AppConstants.WINDOW_SIZE)
        self.geometry(window_size)
        
        self.minsize(*AppConstants.MIN_SIZE)
        self.resizable(True, True)
        
        self.configure(fg_color=ModernTheme.BACKGROUND)
        
        # Salvar tamanho da janela ao fechar
        self.protocol("WM_DELETE_WINDOW", self._on_closing)

    def _init_variables(self) -> None:
        """Inicializa as variáveis da aplicação"""
        self.data_dict: Dict[str, List[InconsistencyItem]] = {}
        self.current_index: int = 0
        self.items: List[InconsistencyItem] = []
        self.total_geral: int = 0
        self.filtro_atual: Optional[str] = None
        self.current_file_path: Optional[str] = None
        self._inconsistencias_originais: List[str] = []
        self._loading = False
        
        # --- ADICIONADO ---
        self.MARKER = "➡ " # Marcador visual para o filtro ativo

    def _create_widgets(self) -> None:
        """Cria todos os widgets da interface"""
        # Container principal com padding
        main_container = ctk.CTkFrame(self, fg_color="transparent")
        main_container.pack(fill="both", expand=True, padx=20, pady=20)
        
        self._create_header(main_container)
        self._create_file_section(main_container)
        self._create_filter_section(main_container)
        self._create_content_section(main_container)
        self._create_navigation_section(main_container)
        self._create_footer(main_container)

    def _create_header(self, parent) -> None:
        """Cria o cabeçalho da aplicação"""
        header_frame = ctk.CTkFrame(parent, fg_color="transparent")
        header_frame.pack(fill="x", pady=(0, 30))
        
        title_label = ctk.CTkLabel(
            header_frame,
            text=f"📊 {AppConstants.TITLE}",
            font=("Segoe UI", 28, "bold"),
            text_color=ModernTheme.TEXT_PRIMARY
        )
        title_label.pack()
        
        # Subtítulo
        self.subtitle_label = ctk.CTkLabel(
            header_frame,
            text="Carregue um arquivo Excel para começar",
            font=("Segoe UI", 14),
            text_color=ModernTheme.TEXT_SECONDARY
        )
        self.subtitle_label.pack(pady=(5, 0))

    def _create_file_section(self, parent) -> None:
        """Cria a seção de carregamento de arquivo"""
        file_section = ctk.CTkFrame(parent, fg_color=ModernTheme.SURFACE, corner_radius=12)
        file_section.pack(fill="x", pady=(0, 20))
        
        # Cabeçalho da seção
        section_header = ctk.CTkFrame(file_section, fg_color="transparent")
        section_header.pack(fill="x", padx=20, pady=(20, 10))
        
        section_title = ctk.CTkLabel(
            section_header,
            text="📁 Gerenciamento de Arquivo",
            font=("Segoe UI", 16, "bold"),
            text_color=ModernTheme.TEXT_PRIMARY,
            anchor="w"
        )
        section_title.pack(side="left")
        
        # Botão de arquivos recentes
        self.recent_files_button = ctk.CTkButton(
            section_header,
            text="📋 Recentes",
            command=self._show_recent_files,
            fg_color=ModernTheme.ACCENT,
            hover_color=ModernTheme.ACCENT_HOVER,
            font=("Segoe UI", 12, "bold"),
            height=30,
            width=100,
            corner_radius=6
        )
        self.recent_files_button.pack(side="right")
        
        # Botões de ação
        button_frame = ctk.CTkFrame(file_section, fg_color="transparent")
        button_frame.pack(fill="x", padx=20, pady=(0, 20))
        
        self.load_button = ctk.CTkButton(
            button_frame,
            text="📂 Carregar Arquivo",
            command=self._load_file_async,
            fg_color=ModernTheme.PRIMARY,
            hover_color=ModernTheme.PRIMARY_HOVER,
            font=("Segoe UI", 14, "bold"),
            height=40,
            corner_radius=8
        )
        self.load_button.pack(side="left", padx=(0, 10))
        
        self.reload_button = ctk.CTkButton(
            button_frame,
            text="🔄 Recarregar",
            command=self._reload_file_async,
            fg_color=ModernTheme.WARNING,
            hover_color=ModernTheme.WARNING_HOVER,
            font=("Segoe UI", 14, "bold"),
            height=40,
            corner_radius=8,
            state="disabled"
        )
        self.reload_button.pack(side="left", padx=(0, 10))
        
        # Progress bar para carregamento
        self.progress_bar = ctk.CTkProgressBar(
            button_frame,
            width=200,
            height=10,
            progress_color=ModernTheme.PRIMARY
        )
        self.progress_bar.pack(side="left", padx=(10, 0))
        self.progress_bar.pack_forget()  # Inicialmente oculto
        
        # Status do arquivo
        self.file_status = ctk.CTkFrame(button_frame, fg_color=ModernTheme.SURFACE_LIGHT, corner_radius=8)
        self.file_status.pack(side="right", fill="x", expand=True, padx=(10, 0))
        
        self.file_label = ctk.CTkLabel(
            self.file_status,
            text="Nenhum arquivo carregado",
            font=("Segoe UI", 12),
            text_color=ModernTheme.TEXT_SECONDARY
        )
        self.file_label.pack(padx=15, pady=10)

    def _create_filter_section(self, parent) -> None:
        """Cria a seção de filtros"""
        filter_section = ctk.CTkFrame(parent, fg_color=ModernTheme.SURFACE, corner_radius=12)
        filter_section.pack(fill="x", pady=(0, 20))
        
        # Cabeçalho da seção
        section_header = ctk.CTkFrame(filter_section, fg_color="transparent")
        section_header.pack(fill="x", padx=20, pady=(20, 15))
        
        section_title = ctk.CTkLabel(
            section_header,
            text="🔍 Filtros e Navegação",
            font=("Segoe UI", 16, "bold"),
            text_color=ModernTheme.TEXT_PRIMARY,
            anchor="w"
        )
        section_title.pack(side="left")
        
        # Botão limpar filtros
        self.clear_filter_button = ctk.CTkButton(
            section_header,
            text="🗑️ Limpar",
            command=self._clear_filters,
            fg_color=ModernTheme.SECONDARY,
            hover_color=ModernTheme.SECONDARY_HOVER,
            font=("Segoe UI", 12, "bold"),
            height=30,
            width=80,
            corner_radius=6
        )
        self.clear_filter_button.pack(side="right")
        
        # Grid de filtros
        filter_grid = ctk.CTkFrame(filter_section, fg_color="transparent")
        filter_grid.pack(fill="x", padx=20, pady=(0, 20))
        
        # Configurar grid
        filter_grid.grid_columnconfigure(0, weight=1)
        filter_grid.grid_columnconfigure(1, weight=1)
        filter_grid.grid_rowconfigure(0, weight=1)
        
        # Menu de tipo de ficha
        ficha_frame = ctk.CTkFrame(filter_grid, fg_color="transparent")
        ficha_frame.grid(row=0, column=0, sticky="ew", padx=(0, 10))
        
        ctk.CTkLabel(
            ficha_frame,
            text="Tipo de Ficha:",
            font=("Segoe UI", 12, "bold"),
            text_color=ModernTheme.TEXT_PRIMARY,
            anchor="w"
        ).pack(fill="x", pady=(0, 5))
        
        self.ficha_menu = ctk.CTkOptionMenu(
            ficha_frame,
            values=["Escolha o tipo de ficha"],
            command=self.select_ficha,
            fg_color=ModernTheme.PRIMARY,
            button_color=ModernTheme.PRIMARY_DARK,
            text_color=ModernTheme.TEXT_PRIMARY,
            dropdown_fg_color=ModernTheme.SURFACE_LIGHT,
            dropdown_text_color=ModernTheme.TEXT_PRIMARY,
            dropdown_hover_color=ModernTheme.PRIMARY_HOVER,
            font=("Segoe UI", 12),
            height=35,
            corner_radius=8
        )
        self.ficha_menu.pack(fill="x")
        self.ficha_menu.set("Escolha o tipo de ficha")
        
        # Menu de inconsistência
        inconsist_frame = ctk.CTkFrame(filter_grid, fg_color="transparent")
        inconsist_frame.grid(row=0, column=1, sticky="ew", padx=(10, 0))
        
        ctk.CTkLabel(
            inconsist_frame,
            text="Filtro de Inconsistência:",
            font=("Segoe UI", 12, "bold"),
            text_color=ModernTheme.TEXT_PRIMARY,
            anchor="w"
        ).pack(fill="x", pady=(0, 5))
        
        self.inconsistencia_menu = ctk.CTkOptionMenu(
            inconsist_frame,
            values=["(nenhum filtro)"],
            fg_color=ModernTheme.ACCENT,
            button_color=ModernTheme.ACCENT_HOVER,
            text_color=ModernTheme.TEXT_PRIMARY,
            dropdown_fg_color=ModernTheme.SURFACE_LIGHT,
            dropdown_text_color=ModernTheme.TEXT_PRIMARY,
            dropdown_hover_color=ModernTheme.ACCENT_HOVER,
            font=("Segoe UI", 12),
            height=35,
            corner_radius=8
        )
        self.inconsistencia_menu.pack(fill="x")
        self.inconsistencia_menu.set("(nenhum filtro)")
        
        # Botão aplicar filtro
        apply_frame = ctk.CTkFrame(filter_section, fg_color="transparent")
        apply_frame.pack(fill="x", padx=20, pady=(0, 20))
        
        self.filter_button = ctk.CTkButton(
            apply_frame,
            text="Aplicar Filtro",
            command=self.apply_filter,
            fg_color=ModernTheme.WARNING,
            hover_color=ModernTheme.WARNING_HOVER,
            font=("Segoe UI", 14, "bold"),
            height=40,
            corner_radius=8,
            width=200
        )
        self.filter_button.pack()

    # --- MÉTODO ADICIONADO ---
    def _update_filter_visuals(self) -> None:
        """
        Atualiza a lista de inconsistências no OptionMenu,
        adicionando um marcador no filtro ativo.
        """
        # Garante que as listas de filtros já foram criadas
        if not hasattr(self, '_inconsistencias_visiveis'):
            return

        marked_visual_list = []
        active_visual_name = "(nenhum filtro)" # Valor padrão

        # Itera sobre os nomes originais e visuais
        for original_name, visual_name in zip(self._inconsistencias_originais, self._inconsistencias_visiveis):
            
            # Compara o nome original com o filtro atual
            if original_name == self.filtro_atual:
                marked_name = f"{self.MARKER}{visual_name}"
                marked_visual_list.append(marked_name)
                # Guarda o nome marcado para definir o texto do botão
                active_visual_name = marked_name 
            else:
                # Adiciona o nome limpo (sem marcador)
                marked_visual_list.append(visual_name)
        
        # Atualiza a lista de valores do menu
        self.inconsistencia_menu.configure(values=marked_visual_list)
        # Define o texto do botão principal para o item ativo
        self.inconsistencia_menu.set(active_visual_name)

    def _create_content_section(self, parent) -> None:
        """Cria a seção de conteúdo"""
        content_section = ctk.CTkFrame(parent, fg_color=ModernTheme.SURFACE, corner_radius=12)
        content_section.pack(fill="both", expand=True, pady=(0, 20))
        
        # Cabeçalho da seção
        content_header = ctk.CTkFrame(content_section, fg_color="transparent")
        content_header.pack(fill="x", padx=20, pady=(20, 15))
        
        section_title = ctk.CTkLabel(
            content_header,
            text="📋 Detalhes da Inconsistência",
            font=("Segoe UI", 16, "bold"),
            text_color=ModernTheme.TEXT_PRIMARY,
            anchor="w"
        )
        section_title.pack(side="left")
        
        # Botões de ação no cabeçalho
        action_frame = ctk.CTkFrame(content_header, fg_color="transparent")
        action_frame.pack(side="right")
        
        self.export_button = ctk.CTkButton(
            action_frame,
            text="📤 Exportar",
            command=self._export_current_view,
            fg_color=ModernTheme.ACCENT,
            hover_color=ModernTheme.ACCENT_HOVER,
            font=("Segoe UI", 12, "bold"),
            height=35,
            corner_radius=6,
            width=100
        )
        self.export_button.pack(side="left", padx=(0, 10))
        
        self.copy_button = ctk.CTkButton(
            action_frame,
            text="📋 Copiar UUID",
            command=self.copy_uuid,
            fg_color=ModernTheme.SUCCESS,
            hover_color=ModernTheme.SUCCESS_HOVER,
            font=("Segoe UI", 12, "bold"),
            height=35,
            corner_radius=6,
            width=120
        )
        self.copy_button.pack(side="left")
        
        # Caixa de texto com estilo moderno
        text_container = ctk.CTkFrame(content_section, fg_color="transparent")
        text_container.pack(fill="both", expand=True, padx=20, pady=(0, 20))
        
        self.info_box = ctk.CTkTextbox(
            text_container,
            wrap="word",
            font=("Consolas", 13),
            fg_color=ModernTheme.SURFACE_LIGHT,
            text_color=ModernTheme.TEXT_PRIMARY,
            border_color=ModernTheme.BORDER,
            border_width=1,
            corner_radius=8
        )
        self.info_box.pack(fill="both", expand=True)

    def _create_navigation_section(self, parent) -> None:
        """Cria a seção de navegação"""
        nav_section = ctk.CTkFrame(parent, fg_color=ModernTheme.SURFACE, corner_radius=12)
        nav_section.pack(fill="x", pady=(0, 20))
        
        # Contador
        counter_frame = ctk.CTkFrame(nav_section, fg_color="transparent")
        counter_frame.pack(fill="x", padx=20, pady=(20, 10))
        
        self.counter_label = ctk.CTkLabel(
            counter_frame,
            text="",
            font=("Segoe UI", 14, "bold"),
            text_color=ModernTheme.TEXT_PRIMARY
        )
        self.counter_label.pack()
        
        # Botões de navegação
        nav_buttons = ctk.CTkFrame(nav_section, fg_color="transparent")
        nav_buttons.pack(fill="x", padx=20, pady=(0, 20))
        
        self.prev_button = ctk.CTkButton(
            nav_buttons,
            text="⬅️ Anterior",
            command=self.show_previous,
            fg_color=ModernTheme.SECONDARY,
            hover_color=ModernTheme.SECONDARY_HOVER,
            font=("Segoe UI", 14, "bold"),
            height=45,
            corner_radius=8,
            width=150
        )
        self.prev_button.pack(side="left")
        
        # Input para ir para item específico
        goto_frame = ctk.CTkFrame(nav_buttons, fg_color="transparent")
        goto_frame.pack(side="left", fill="x", expand=True, padx=20)
        
        ctk.CTkLabel(
            goto_frame,
            text="Ir para:",
            font=("Segoe UI", 12),
            text_color=ModernTheme.TEXT_SECONDARY
        ).pack(side="left", padx=(0, 5))
        
        self.goto_entry = ctk.CTkEntry(
            goto_frame,
            placeholder_text="Nº",
            font=("Segoe UI", 12),
            width=60,
            height=35
        )
        self.goto_entry.pack(side="left", padx=(0, 5))
        self.goto_entry.bind("<Return>", self._goto_item)
        
        self.goto_button = ctk.CTkButton(
            goto_frame,
            text="Ir",
            command=self._goto_item,
            fg_color=ModernTheme.PRIMARY,
            hover_color=ModernTheme.PRIMARY_HOVER,
            font=("Segoe UI", 12, "bold"),
            height=35,
            width=50
        )
        self.goto_button.pack(side="left")
        
        self.next_button = ctk.CTkButton(
            nav_buttons,
            text="Próximo ➡️",
            command=self.show_next,
            fg_color=ModernTheme.SECONDARY,
            hover_color=ModernTheme.SECONDARY_HOVER,
            font=("Segoe UI", 14, "bold"),
            height=45,
            corner_radius=8,
            width=150
        )
        self.next_button.pack(side="right")

    def _create_footer(self, parent) -> None:
        """Cria o rodapé da aplicação"""
        footer = ctk.CTkFrame(parent, fg_color="transparent")
        footer.pack(fill="x")
        
        # Informações de atalhos
        shortcuts_label = ctk.CTkLabel(
            footer,
            text="💡 Atalhos: Ctrl+O (Abrir) | Ctrl+R (Recarregar) | ←/→ (Navegar) | Ctrl+E (Exportar)",
            font=("Segoe UI", 10),
            text_color=ModernTheme.TEXT_SECONDARY
        )
        shortcuts_label.pack()

    def _setup_keyboard_shortcuts(self) -> None:
        """Configura atalhos de teclado"""
        self.bind('<Control-o>', lambda e: self._load_file_async())
        self.bind('<Control-r>', lambda e: self._reload_file_async())
        self.bind('<Control-e>', lambda e: self._export_current_view())
        self.bind('<Left>', lambda e: self.show_previous())
        self.bind('<Right>', lambda e: self.show_next())
        self.bind('<Up>', lambda e: self.show_previous())
        self.bind('<Down>', lambda e: self.show_next())
        self.bind('<F5>', lambda e: self._reload_file_async())
        
        # Foco na janela para capturar teclas
        self.focus_set()

    def _load_recent_files_menu(self) -> None:
        """Carrega menu de arquivos recentes"""
        # Este método será implementado quando necessário
        pass

    def _apply_saved_config(self) -> None:
        """Aplica configurações salvas"""
        # Implementar aplicação de configurações se necessário
        pass

    def _show_recent_files(self) -> None:
        """Mostra menu de arquivos recentes"""
        recent_files = self.config_manager.config.get('recent_files', [])
        
        if not recent_files:
            MessageManager.show_message(
                self, MessageType.INFO, "Arquivos Recentes", 
                "Nenhum arquivo recente encontrado."
            )
            return
        
        # Criar janela de seleção
        recent_window = ctk.CTkToplevel(self)
        recent_window.title("Arquivos Recentes")
        recent_window.geometry("500x400")
        recent_window.configure(fg_color=ModernTheme.SURFACE)
        recent_window.transient(self)
        recent_window.grab_set()
        
        # Lista de arquivos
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
        """Carrega um arquivo recente"""
        window.destroy()
        self._load_file_data(file_path)

    # --- MÉTODO MODIFICADO ---
    def _clear_filters(self) -> None:
        """Limpa todos os filtros aplicados"""
        # self.inconsistencia_menu.set("(nenhum filtro)") # Linha removida
        self.filtro_atual = None
        
        # Adicionada chamada para atualizar visuais
        self._update_filter_visuals()
        
        # Recarregar dados do tipo de ficha atual
        tipo_atual = self.ficha_menu.get()
        if tipo_atual != "Escolha o tipo de ficha":
            self.select_ficha(tipo_atual)

    def _goto_item(self, event=None) -> None:
        """Vai para um item específico"""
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
        """Exporta a visualização atual para arquivo"""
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
        
        if not file_path:
            return
        
        try:
            if file_path.endswith('.xlsx'):
                self._export_to_excel(file_path)
            elif file_path.endswith('.csv'):
                self._export_to_csv(file_path)
            else:
                self._export_to_text(file_path)
            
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
        """Exporta dados para Excel"""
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
        """Exporta dados para CSV"""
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
        """Exporta dados para texto"""
        with open(file_path, 'w', encoding='utf-8') as f:
            for i, item in enumerate(self.items, 1):
                f.write(f"=== Item {i} ===\n")
                f.write(f"UUID: {item.uuid}\n")
                f.write(f"Regras de Negócio: {item.business_rules or 'Sem inconsistências'}\n")
                f.write(f"Campos Obrigatórios: {item.mandatory_fields or 'Sem inconsistências'}\n")
                f.write(f"Erros Estruturais: {item.structural_errors or 'Sem inconsistências'}\n")
                f.write("\n" + "="*50 + "\n\n")

    def _load_file_async(self) -> None:
        """Carrega arquivo de forma assíncrona"""
        if self._loading:
            return
        
        file_path = filedialog.askopenfilename(
            title="Selecionar arquivo Excel",
            filetypes=[("Arquivos Excel", "*.xlsx"), ("Todos os arquivos", "*.*")]
        )
        
        if not file_path:
            return
        
        self._start_loading()
        
        # Executar em thread separada
        future = self.executor.submit(self._load_file_data_threaded, file_path)
        self._check_loading_complete(future)

    def _reload_file_async(self) -> None:
        """Recarrega arquivo de forma assíncrona"""
        if self._loading:
            return
        
        if not self.current_file_path or not os.path.exists(self.current_file_path):
            MessageManager.show_message(
                self, MessageType.ERROR, "Erro de Recarregamento",
                "Nenhum arquivo para recarregar ou arquivo não encontrado."
            )
            return
        
        self._start_loading()
        
        # Executar em thread separada
        future = self.executor.submit(self._load_file_data_threaded, self.current_file_path)
        self._check_loading_complete(future)

    def _start_loading(self) -> None:
        """Inicia estado de carregamento"""
        self._loading = True
        self.subtitle_label.configure(text="⏳ Carregando arquivo, aguarde...")
        self.load_button.configure(state="disabled")
        self.reload_button.configure(state="disabled")
        
        # Mostrar progress bar
        self.progress_bar.pack(side="left", padx=(10, 0))
        self.progress_bar.set(0)
        self._animate_progress_bar()

    def _animate_progress_bar(self) -> None:
        """Anima a barra de progresso durante carregamento"""
        if self._loading:
            current = self.progress_bar.get()
            if current < 0.9:
                self.progress_bar.set(current + 0.1)
            else:
                self.progress_bar.set(0.1)
            self.after(200, self._animate_progress_bar)

    def _finish_loading(self, success: bool, message: str = "") -> None:
        """Finaliza estado de carregamento"""
        self._loading = False
        self.load_button.configure(state="normal")
        
        # Esconder progress bar
        self.progress_bar.pack_forget()
        
        if success:
            self.reload_button.configure(state="normal")
            self.subtitle_label.configure(text=message)
        else:
            self.subtitle_label.configure(text="❌ Erro ao carregar arquivo")

    def _check_loading_complete(self, future) -> None:
        """Verifica se o carregamento foi concluído"""
        if future.done():
            try:
                result = future.result()
                self._process_loading_result(result)
            except Exception as e:
                logging.error(f"Erro no carregamento: {e}")
                self._finish_loading(False)
                MessageManager.show_message(
                    self, MessageType.ERROR, "Erro ao Carregar Arquivo",
                    f"Ocorreu um erro ao processar o arquivo:\n\n{str(e)}\n\nVerifique se o arquivo não está aberto em outro programa."
                )
        else:
            self.after(100, lambda: self._check_loading_complete(future))

    def _load_file_data_threaded(self, file_path: str) -> dict:
        """Carrega dados do arquivo em thread separada"""
        data = pd.read_excel(file_path, engine='openpyxl')
        
        is_valid, missing_cols = DataProcessor.validate_file_data(data)
        if not is_valid:
            raise ValueError(f"Arquivo inválido. Colunas ausentes: {', '.join(missing_cols)}")
        
        data_dict, total_geral = DataProcessor.process_file_data(data)
        
        return {
            'data_dict': data_dict,
            'total_geral': total_geral,
            'file_path': file_path
        }

    def _process_loading_result(self, result: dict) -> None:
        """Processa resultado do carregamento"""
        self.data_dict = result['data_dict']
        self.total_geral = result['total_geral']
        self.current_file_path = result['file_path']
        
        # Adicionar aos arquivos recentes
        self.config_manager.add_recent_file(self.current_file_path)
        
        # Atualizar interface
        tipos_ficha = list(self.data_dict.keys())
        self.ficha_menu.configure(values=tipos_ficha)
        if tipos_ficha:
            self.ficha_menu.set(tipos_ficha[0])
            self.select_ficha(tipos_ficha[0])
        
        self.inconsistencia_menu.set("(nenhum filtro)")
        
        # Atualizar label do arquivo
        file_name = Path(self.current_file_path).name
        self.file_label.configure(
            text=f"✅ {file_name}",
            text_color=ModernTheme.SUCCESS
        )
        
        # Reset estado
        self.current_index = 0
        self.filtro_atual = None
        
        success_message = f"✅ Arquivo carregado com sucesso! ({self.total_geral} fichas)"
        self._finish_loading(True, success_message)
        self.show_item()
        
        MessageManager.show_message(
            self, MessageType.SUCCESS, "Sucesso!",
            f"Arquivo carregado com sucesso!\n\n📊 Total de fichas: {self.total_geral}\n📁 Tipos de ficha: {len(tipos_ficha)}"
        )

    def _validate_file_data(self, data: pd.DataFrame) -> bool:
        """Valida se o arquivo possui as colunas necessárias"""
        is_valid, missing_cols = DataProcessor.validate_file_data(data)
        if not is_valid:
            MessageManager.show_message(
                self, MessageType.ERROR, "Arquivo Inválido",
                f"O arquivo não possui as colunas obrigatórias:\n\n{', '.join(missing_cols)}\n\nVerifique se o arquivo Excel está no formato correto."
            )
        return is_valid

    def _load_file_data(self, file_path: str) -> None:
        """Método de compatibilidade - usar _load_file_async"""
        self._load_file_data_threaded(file_path)

    def select_ficha(self, tipo: str) -> None:
        """Seleciona um tipo de ficha"""
        if tipo == "Escolha o tipo de ficha":
            return
            
        self.filtro_atual = None
        todas_fichas = self.data_dict.get(tipo, [])
        self.items = todas_fichas
        self.current_index = 0
        self.update_inconsistencia_menu(todas_fichas)
        self.show_item()

    # --- MÉTODO MODIFICADO ---
    def update_inconsistencia_menu(self, fichas: List[InconsistencyItem]) -> None:
        """Atualiza o menu de inconsistências baseado nas fichas"""
        inconsistencias = set()

        for ficha in fichas:
            inconsistencias.update(ficha.get_all_inconsistencies())

        lista_inconsistencias = sorted(inconsistencias)
        self._inconsistencias_originais = ["(nenhum filtro)"] + lista_inconsistencias

        def format_filtro_display(filtro: str) -> str:
            """Formata o nome exibido do filtro"""
            filtro = filtro.strip()
            # Se houver pelo menos dois ':' mostrar apenas o que vem depois do segundo
            parts = filtro.split(":", 2)
            if len(parts) >= 3:
                display = parts[2].strip()
            elif "1:" in filtro:
                display = filtro.split("1:", 1)[1].strip()
            else:
                display = filtro

            # Limitar comprimento exibido para evitar overflow na UI
            MAX_LEN = 130
            if len(display) > MAX_LEN:
                return display[: MAX_LEN - 3].strip() + "..."
            return display

        # Criar uma lista visível formatada
        filtros_formatados = ["(nenhum filtro)"] + [
            format_filtro_display(f) for f in lista_inconsistencias
        ]

        # Salvar o original e o formatado em paralelo
        self._inconsistencias_originais = ["(nenhum filtro)"] + lista_inconsistencias
        # Tornar as entradas visíveis únicas (adiciona sufixo invisível) para
        # evitar colisões quando houver filtros com o mesmo texto exibido.
        UNIQUE_SUFFIX_CHAR = "\u200B"  # zero-width space
        visiveis_unicos: List[str] = []
        for idx, vis in enumerate(filtros_formatados):
            if vis == "(nenhum filtro)":
                visiveis_unicos.append(vis)
            else:
                visiveis_unicos.append(f"{vis}{UNIQUE_SUFFIX_CHAR}{idx}")

        self._inconsistencias_visiveis = visiveis_unicos

        # Atualizar o menu com os valores formatados
        # self.inconsistencia_menu.configure(values=filtros_formatados) # Linha removida
        # self.inconsistencia_menu.set("(nenhum filtro)") # Linha removida
        
        # Adicionada chamada para o novo método
        self._update_filter_visuals()

    # --- MÉTODO MODIFICADO ---
    def apply_filter(self) -> None:
        """Aplica o filtro selecionado"""
        tipo = self.ficha_menu.get()
        
        if tipo == "Escolha o tipo de ficha" or not self.data_dict:
            MessageManager.show_message(
                self, MessageType.ERROR, "Filtro Inválido",
                "Primeiro selecione um tipo de ficha para aplicar filtros."
            )
            return
        
        todas_fichas = self.data_dict.get(tipo, [])
        
        # Lógica modificada para limpar o marcador
        filtro_visivel = self.inconsistencia_menu.get()
        # Limpa o marcador do texto para encontrar o original
        clean_filtro_visivel = filtro_visivel.removeprefix(self.MARKER)
        
        try:
            # Usa a lista visível (limpa) para achar o índice
            idx = self._inconsistencias_visiveis.index(clean_filtro_visivel)
            filtro_selecionado = self._inconsistencias_originais[idx]
        except ValueError:
            filtro_selecionado = clean_filtro_visivel  # fallback
        
        
        if filtro_selecionado == "(nenhum filtro)":
            self.items = todas_fichas
            self.filtro_atual = None
        else:
            self.items = [
                ficha for ficha in todas_fichas
                if ficha.has_inconsistency(filtro_selecionado)
            ]
            self.filtro_atual = filtro_selecionado
        
        self.current_index = 0
        self.show_item()
        
        # Adicionada chamada para atualizar visuais
        self._update_filter_visuals()

    def show_item(self) -> None:
        """Exibe o item atual na interface"""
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
        
        # Copia UUID automaticamente se configurado
        if self.config_manager.config.get('auto_copy_uuid', True):
            pe.copy(item.uuid)
        
        # Atualiza contador
        contador = self._get_counter_text()
        self.counter_label.configure(text=contador)
        
        # Atualiza botões de navegação
        self._update_navigation_buttons()

    def _format_item_text(self, item: InconsistencyItem) -> str:
        """Formata o texto do item para exibição"""
        sections = [
            ("🆔 UUID", item.uuid),
            ("📋 Regras de Negócio", item.business_rules if item.business_rules else "✅ Sem inconsistências"),
            ("📝 Campos Obrigatórios", item.mandatory_fields if item.mandatory_fields else "✅ Sem inconsistências"),
            ("⚠️ Erros Estruturais", item.structural_errors if item.structural_errors else "✅ Sem inconsistências")
        ]
        
        formatted_sections = []
        for title, content in sections:
            formatted_sections.append(f"{title}")
            formatted_sections.append("━" * 50)
            
            if content.startswith("✅"):
                formatted_sections.append(f"{content}")
            else:
                # Formatar inconsistências em lista
                if ";" in content:
                    inconsistencias = [item.strip() for item in content.split(";") if item.strip()]
                    for i, inconsist in enumerate(inconsistencias, 1):
                        formatted_sections.append(f"  {i}. {inconsist}")
                else:
                    formatted_sections.append(f"  • {content}")
            
            formatted_sections.append("")  # Linha em branco
        
        return "\n".join(formatted_sections).rstrip()

    def _get_counter_text(self) -> str:
        """Retorna o texto do contador"""
        if not self.items:
            return ""
        
        atual = self.current_index + 1
        total_filtrado = len(self.items)
        restantes = total_filtrado - atual
        return f"📊 Item: {atual}/{total_filtrado} | ⏳ Restantes: {restantes} | 📁 Total geral: {self.total_geral}"


    def _update_navigation_buttons(self) -> None:
        """Atualiza o estado dos botões de navegação"""
        if not self.items:
            self.prev_button.configure(state="disabled")
            self.next_button.configure(state="disabled")
            self.goto_button.configure(state="disabled")
            return
        
        # Habilita/desabilita botões baseado na posição atual
        can_go_prev = self.current_index > 0
        can_go_next = self.current_index < len(self.items) - 1
        
        self.prev_button.configure(
            state="normal" if can_go_prev else "disabled",
            fg_color=ModernTheme.SECONDARY if can_go_prev else ModernTheme.SURFACE_LIGHT
        )
        self.next_button.configure(
            state="normal" if can_go_next else "disabled",
            fg_color=ModernTheme.SECONDARY if can_go_next else ModernTheme.SURFACE_LIGHT
        )
        self.goto_button.configure(state="normal")

    def copy_uuid(self) -> None:
        """Copia o UUID do item atual"""
        if not self.items or self.current_index >= len(self.items):
            MessageManager.show_message(
                self, MessageType.ERROR, "Erro ao Copiar",
                "Nenhum UUID disponível para copiar."
            )
            return
            
        uuid = self.items[self.current_index].uuid
        pe.copy(uuid)
        
        # Mostrar notificação se configurado
        if self.config_manager.config.get('show_notifications', True):
            self._show_copy_notification(uuid)

    def _show_copy_notification(self, uuid: str) -> None:
        """Mostra uma notificação visual de que o UUID foi copiado"""
        notification = ctk.CTkToplevel(self)
        notification.title("UUID Copiado")
        notification.geometry("350x150")
        notification.resizable(False, False)
        notification.configure(fg_color=ModernTheme.SUCCESS)
        
        # Remover decorações da janela
        notification.overrideredirect(True)
        
        # Posicionar no centro da tela
        notification.update_idletasks()
        x = (notification.winfo_screenwidth() // 2) - (350 // 2)
        y = (notification.winfo_screenheight() // 2) - (150 // 2)
        notification.geometry(f"350x150+{x}+{y}")
        
        # Conteúdo da notificação
        ctk.CTkLabel(
            notification,
            text="📋",
            font=("Segoe UI", 32),
            text_color=ModernTheme.TEXT_PRIMARY
        ).pack(pady=(20, 5))
        
        ctk.CTkLabel(
            notification,
            text="UUID copiado com sucesso!",
            font=("Segoe UI", 14, "bold"),
            text_color=ModernTheme.TEXT_PRIMARY
        ).pack()
        
        ctk.CTkLabel(
            notification,
            text=uuid,
            font=("Consolas", 12),
            text_color=ModernTheme.TEXT_PRIMARY
        ).pack(pady=(5, 20))
        
        # Auto-fechar após 2 segundos
        notification.after(2000, notification.destroy)

    def show_next(self) -> None:
        """Mostra o próximo item"""
        if self.current_index < len(self.items) - 1:
            self.current_index += 1
            self.show_item()
        else:
            MessageManager.show_message(
                self, MessageType.INFO, "Fim da Lista",
                "Você chegou ao último item da lista."
            )

    def show_previous(self) -> None:
        """Mostra o item anterior"""
        if self.current_index > 0:
            self.current_index -= 1
            self.show_item()
        else:
            MessageManager.show_message(
                self, MessageType.INFO, "Início da Lista",
                "Você está no primeiro item da lista."
            )

    def _on_closing(self) -> None:
        """Chamado quando a aplicação está sendo fechada"""
        # Salvar configurações
        self.config_manager.config['last_window_size'] = self.geometry()
        self.config_manager.save_config()
        
        # Fechar executor de threads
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