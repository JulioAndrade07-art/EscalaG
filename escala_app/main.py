"""Ponto de entrada principal do aplicativo desktop EscalaBlocos."""

from __future__ import annotations

import sys

from PySide6.QtWidgets import QApplication

from escala_app.config import APP_NAME, garantir_diretorios
from escala_app.ui.janela_principal import JanelaPrincipal
from escala_app.ui.temas.escuro import QSS_TEMA_ESCURO


def criar_aplicacao(argv: list[str] | None = None) -> tuple[QApplication, JanelaPrincipal]:
    """Inicializa a aplicação PySide6, aplica o tema escuro e cria a janela principal."""
    garantir_diretorios()
    app = QApplication.instance() or QApplication(argv if argv is not None else sys.argv)
    app.setApplicationName(APP_NAME)
    app.setStyleSheet(QSS_TEMA_ESCURO)
    janela = JanelaPrincipal()
    return app, janela


def main() -> int:
    app, janela = criar_aplicacao()
    janela.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
