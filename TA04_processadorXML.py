#!/usr/bin/env python3
import argparse
import sys
import os
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Optional, Tuple, Dict
from datetime import datetime, timedelta

# ANSI colors
RESET = "\033[0m"
BOLD = "\033[1m"
FG_GREEN = "\033[32m"
FG_CYAN = "\033[36m"
FG_YELLOW = "\033[33m"
FG_MAGENTA = "\033[35m"
FG_BLUE = "\033[34m"

def color(text: str, code: str) -> str:
    return f"{code}{text}{RESET}"

def short_text(s: Optional[str], max_len: int = 120) -> str:
    if not s:
        return ""
    s = s.strip()
    return s[:max_len] + "…" if len(s) > max_len else s

def format_attribs(attrib: dict) -> str:
    if not attrib:
        return ""
    return " " + " ".join(
        [f'{color(k, FG_CYAN)}={color(repr(v), FG_MAGENTA)}' for k, v in attrib.items()]
    )

# --- Parsing helpers ---
def parse_marca_de_temps(s: str) -> Optional[datetime]:
    try:
        return datetime.strptime(s.strip(), "%d/%m/%Y %H:%M:%S")
    except Exception:
        return None

def parse_dia_i_hora(dia: str, hora: Optional[str]) -> Optional[datetime]:
    try:
        d = datetime.strptime(dia.strip(), "%d/%m/%Y")
    except Exception:
        return None
    if hora:
        try:
            h = datetime.strptime(hora.strip(), "%H:%M:%S")
            return datetime(d.year, d.month, d.day, h.hour, h.minute, h.second)
        except Exception:
            pass
    return datetime(d.year, d.month, d.day, 0, 0, 0)

def within_one_calendar_month(incident: datetime, send: datetime) -> bool:
    if send < incident:
        return False
    months_diff = (send.year - incident.year) * 12 + (send.month - incident.month)
    if months_diff == 0:
        return True
    if months_diff == 1:
        return send.day <= incident.day
    return False

# --- Extract fields ---
def extract_texts(elem: ET.Element) -> Tuple[
    Optional[str], Optional[str], Optional[str], Optional[str], Optional[str], Optional[str]
]:
    marca = None
    dia = None
    hora = None
    urgencia = None
    equip = None
    codi = None
    for child in elem.iter():
        ctag = (child.tag or "").lower()
        ctext = (child.text or "").strip()
        if not ctext:
            continue
        if ctag == "marca_de_temps" and not marca:
            marca = ctext
        elif ctag == "dia_que_ha_passat" and not dia:
            dia = ctext
        elif ctag == "a_quina_hora_ha_passat_aproximadament" and not hora:
            hora = ctext
        elif ctag == "nivell_d_urg_ncia__1_molt_urgent__3_poc_urgent_" and not urgencia:
            urgencia = ctext
        elif ctag == "equip_afectat" and not equip:
            equip = ctext
        elif ctag == "codi_de_l_equip_afectat" and not codi:
            codi = ctext
    return marca, dia, hora, urgencia, equip, codi

def combined_text_of_element(elem: ET.Element) -> str:
    parts = []
    if elem.text:
        parts.append(elem.text.strip())
    for c in elem.iter():
        if c is elem:
            continue
        if c.text:
            parts.append(c.text.strip())
    return " ".join(p for p in parts if p)

# --- Sensibility checks ---
def is_sensible_element(elem: ET.Element, now: datetime, max_age_years: int, max_text_len: int) -> bool:
    if len(combined_text_of_element(elem)) > max_text_len:
        return False
    marca_txt, dia_txt, hora_txt, _, _, _ = extract_texts(elem)
    incident_dt = parse_dia_i_hora(dia_txt, hora_txt) if dia_txt else None
    send_dt = parse_marca_de_temps(marca_txt) if marca_txt else None
    if incident_dt and send_dt:
        if incident_dt > send_dt:
            return False
        if not within_one_calendar_month(incident_dt, send_dt):
            return False
        age_limit = now - timedelta(days=365 * max_age_years)
        if incident_dt < age_limit or send_dt < age_limit:
            return False
        if incident_dt > now or send_dt > now:
            return False
    return True

# --- Printing ---
def print_element_tree(elem: ET.Element, prefix: str = "", is_last: bool = True) -> None:
    branch = "└─" if is_last else "├─"
    tag_text = color(elem.tag, BOLD + FG_GREEN)
    attrib_text = format_attribs(elem.attrib)
    kids = list(elem)
    text = short_text(elem.text)
    line = f"{prefix}{branch} {tag_text}{attrib_text}"
    if text:
        line += f" : {color(text, FG_YELLOW)}"
    print(line)
    child_prefix = prefix + ("   " if is_last else "│  ")
    for i, ch in enumerate(kids):
        print_element_tree(ch, child_prefix, i == len(kids) - 1)

# --- Core parse ---
def parse_and_show(path: Path, max_age_years: int, max_text_len: int, opcion: int) -> None:
    if not path.exists():
        print(color("Error:", FG_MAGENTA), f"file not found: {path}")
        return
    try:
        tree = ET.parse(path)
        root = tree.getroot()
    except ET.ParseError as e:
        print(color("XML parse error:", FG_MAGENTA), e)
        return

    now = datetime.now()
    print(color("XML file:", BOLD), color(str(path.resolve()), FG_CYAN))
    print(color("Root:", BOLD), color(root.tag, FG_GREEN), end="\n\n")

    children = list(root)
    total_records = len(children)
    skipped = 0
    urg1, urg2, urg3 = [], [], []
    dispositivos: Dict[Tuple[str, str], Tuple[int, int]] = {}

    for rec in children:
        if not is_sensible_element(rec, now, max_age_years, max_text_len):
            skipped += 1
            continue

        marca, dia, hora, urg, equip, codi = extract_texts(rec)

        # Clasificación por urgencia
        if urg == "1":
            urg1.append(rec)
        elif urg == "2":
            urg2.append(rec)
        else:
            urg3.append(rec)  # por defecto si falta dato o es "3"

        # Conteo de dispositivos y urgencia mínima
        if equip and codi:
            clave = (equip, codi)
            urgencia_val = int(urg) if urg and urg.isdigit() else 3
            if clave in dispositivos:
                count, min_urg = dispositivos[clave]
                dispositivos[clave] = (count + 1, min(min_urg, urgencia_val))
            else:
                dispositivos[clave] = (1, urgencia_val)

    # Mostrar según opción
    if opcion == 1:  # Registros
        for group, label in [
            (urg1, "Muy urgente (1)"),
            (urg2, "Urgencia media (2)"),
            (urg3, "Poco urgente (3)"),
        ]:
            if group:
                print(color(f"=== Registros {label} ===", BOLD))
                for i, rec in enumerate(group):
                    print_element_tree(rec, "", i == len(group) - 1)

    elif opcion == 2:  # Dispositivos registrados/afectados
        print(color("Ranking de dispositivos con errores:", BOLD))
        ranking = sorted(dispositivos.items(), key=lambda kv: (-kv[1][0], kv[1][1]))
        for (equip, codi), (count, urgencia_min) in ranking:
            urg_label = {1: "Muy urgente", 2: "Urgencia media", 3: "Poco urgente"}.get(urgencia_min, "Desconocida")
            print(
                f"{color(equip, FG_CYAN)} (código {codi}) -> "
                f"{color(str(count), FG_GREEN)} errores, urgencia mínima: {color(urg_label, FG_YELLOW)}"
            )

    elif opcion == 3:  # Resumen
        print(color("Resumen:", BOLD))
        print(f"Total de registros en el XML: {color(str(total_records), FG_CYAN)}")
        print(f"Registros omitidos: {color(str(skipped), FG_MAGENTA)}")
        print(f" - Urgencia 1 (muy urgente): {color(str(len(urg1)), FG_GREEN)}")
        print(f" - Urgencia 2 (media): {color(str(len(urg2)), FG_YELLOW)}")
        print(f" - Urgencia 3 (poco urgente): {color(str(len(urg3)), FG_BLUE)}")

# --- Menu & loop ---
def clear_screen() -> None:
    # Evita dependencias de TERM usando secuencias ANSI en sistemas sin 'clear'
    try:
        if os.name == "nt":
            os.system("cls")
        else:
            # Si TERM no está definido o 'clear' falla, usa ANSI
            term = os.environ.get("TERM")
            rc = os.system("clear") if term else 1
            if rc != 0:
                # Limpia pantalla y coloca el cursor al inicio
                print("\033[2J\033[H", end="", flush=True)
    except Exception:
        print("\033[2J\033[H", end="", flush=True)

def pedir_opcion() -> int:
    print(color("Seleccione una funcionalidad:", BOLD))
    print("  1. Registros")
    print("  2. Dispositivos registrados/afectados")
    print("  3. Resumen")
    while True:
        try:
            s = input(color("Opción [1-3]: ", FG_CYAN)).strip()
        except EOFError:
            print(color("No se recibió opción.", FG_MAGENTA))
            sys.exit(1)
        if s in {"1", "2", "3"}:
            return int(s)
        print(color("Opción inválida. Intente de nuevo.", FG_MAGENTA))

def preguntar_volver() -> bool:
    while True:
        try:
            s = input(color("\n¿Volver al menú? (s/n): ", FG_CYAN)).strip().lower()
        except EOFError:
            return False
        if s in {"s", "si", "sí", "y", "yes", "yeah", "yep", "sure", "of course", "affirmative", "1", "true", "ok", "okay", "certainly", "d'acord", "ja", "oui", "da", "hai", "sim", "tak", "ano"}:
            return True
        if s in {"n", "no", "nah", "nope", "never", "0", "false", "not", "negative", "never mind", "non", "nein", "niet", "não", "nie"}:
            return False
        print(color("Respuesta inválida. Use 's' o 'n'.", FG_MAGENTA))

def main():
    p = argparse.ArgumentParser(
        description="Pretty print XML with date filtering, urgency ordering and device ranking."
    )
    p.add_argument("xml_path", nargs="?", help="Path to XML file")
    p.add_argument("--max-age-years", type=int, default=10, help="Maximum allowed age in years")
    p.add_argument("--max-text-len", type=int, default=500, help="Maximum combined text length per record")
    args = p.parse_args()

    if not args.xml_path:
        try:
            args.xml_path = input("Enter absolute path to XML file: ").strip()
        except EOFError:
            print("No path provided.")
            sys.exit(1)

    path = Path(args.xml_path)
    if not path.exists():
        print(color("Error:", FG_MAGENTA), f"file not found: {path}")
        sys.exit(1)

    while True:
        clear_screen()
        opcion = pedir_opcion()
        clear_screen()
        parse_and_show(path, args.max_age_years, args.max_text_len, opcion)
        if not preguntar_volver():
            print(color("\nFin del programa.", BOLD))
            break

if __name__ == "__main__":
    main()
