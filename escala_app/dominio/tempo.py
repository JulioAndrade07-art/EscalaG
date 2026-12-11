"""Utilitários de tempo, intervalos, horários que atravessam a meia-noite e snap de 15 min."""

from __future__ import annotations

from datetime import date, datetime, time, timedelta


def hm_para_min(hhmm: str) -> int:
    """Converte 'HH:MM' ou 'HHhMM' ou 'HHh' em minutos desde 00:00."""
    texto = hhmm.strip().lower().replace("h", ":")
    if ":" not in texto:
        return int(texto) * 60
    partes = texto.split(":")
    horas = int(partes[0])
    minutos = int(partes[1]) if len(partes) > 1 and partes[1] else 0
    return horas * 60 + minutos


def min_para_hm(minutos: int, usar_h: bool = False) -> str:
    """Formata minutos (mesmo >= 1440 para durações ou mod 1440 para relógio)."""
    neg = minutos < 0
    total = abs(int(minutos))
    h, m = divmod(total, 60)
    sinal = "-" if neg else ""
    if usar_h:
        return f"{sinal}{h:02d}h{m:02d}"
    return f"{sinal}{h:02d}:{m:02d}"


def min_relogio_para_hm(minutos: int, usar_h: bool = False) -> str:
    """Formata horário no relógio 24h (00:00..23:59)."""
    return min_para_hm(int(minutos) % 1440, usar_h=usar_h)


def formatar_duracao(minutos: int) -> str:
    """Formata duração legível, ex.: 514 -> '8h34', 480 -> '8h00', 2570 -> '42h50'."""
    neg = minutos < 0
    total = abs(int(minutos))
    h, m = divmod(total, 60)
    sinal = "-" if neg else ""
    return f"{sinal}{h}h{m:02d}"


def formatar_faixa_curta(inicio_min: int, duracao_min: int) -> str:
    """Ex.: (300, 540) -> '05-14'; (300, 574) -> '05:00-14:34'."""
    fim_min = (inicio_min + duracao_min) % 1440
    if inicio_min % 60 == 0 and fim_min % 60 == 0:
        return f"{inicio_min // 60:02d}-{fim_min // 60:02d}"
    return f"{min_relogio_para_hm(inicio_min)}-{min_relogio_para_hm(fim_min)}"


def ajustar_snap(minutos: int, passo: int = 15) -> int:
    """Arredonda minutos para o múltiplo mais próximo de `passo` (padrão 15 min)."""
    return int(round(minutos / passo)) * passo


def inicio_fim_reais(dia: date, hora_inicio_min: int, duracao_min: int) -> tuple[datetime, datetime]:
    """Retorna (datetime_inicio, datetime_fim) reais, lidando com virada da meia-noite."""
    base = datetime.combine(dia, time(0, 0))
    inicio = base + timedelta(minutes=hora_inicio_min)
    fim = inicio + timedelta(minutes=duracao_min)
    return inicio, fim


def duracao_entre_horarios(inicio_min: int, fim_min: int) -> int:
    """Calcula duração em minutos entre dois horários de relógio; se fim <= inicio, atravessa meia-noite."""
    diff = (fim_min - inicio_min) % 1440
    return diff if diff > 0 else 1440


def minutos_noturnos(hora_inicio_min: int, duracao_min: int, inicio_noite: int = 22 * 60, fim_noite: int = 5 * 60) -> int:
    """Conta quantos minutos de um turno caem na janela noturna (22:00–05:00)."""
    contagem = 0
    for offset in range(duracao_min):
        m = (hora_inicio_min + offset) % 1440
        if m >= inicio_noite or m < fim_noite:
            contagem += 1
    return contagem


def datas_da_escala(data_inicio: date, num_semanas: int) -> list[date]:
    """Lista todas as datas consecutivas da escala."""
    return [data_inicio + timedelta(days=i) for i in range(num_semanas * 7)]


def inicio_semana_civil(dia: date) -> date:
    """Retorna a segunda-feira da semana civil à qual `dia` pertence."""
    return dia - timedelta(days=dia.weekday())


def agrupar_por_semana_civil(datas: list[date]) -> list[list[date]]:
    """Agrupa datas ordenadas por semana civil (segunda a domingo)."""
    grupos: dict[date, list[date]] = {}
    for d in sorted(datas):
        seg = inicio_semana_civil(d)
        grupos.setdefault(seg, []).append(d)
    return [grupos[k] for k in sorted(grupos.keys())]
