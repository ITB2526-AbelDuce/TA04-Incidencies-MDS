# python
import argparse
import csv
import os
import re
import xml.etree.ElementTree as ET

def _safe_tag(name: str) -> str:
    if name is None:
        return "field"
    s = re.sub(r'\s+', '_', name.strip())
    s = re.sub(r'[^A-Za-z0-9_\-\.]', '_', s)
    if re.match(r'^[0-9\.\-]', s):
        s = '_' + s
    return s or "field"

def csv_to_xml_stream(input_csv: str, output_xml: str,
                      root_name: str = "root", record_name: str = "registro",
                      encoding: str = "utf-8") -> None:
    with open(input_csv, newline='', encoding=encoding) as cf, \
         open(output_xml, 'w', encoding=encoding, newline='') as xf:
        reader = csv.DictReader(cf)
        xf.write(f'<?xml version="1.0" encoding="{encoding}"?>\n')
        xf.write(f'<{root_name}>\n')

        headers = reader.fieldnames or []
        sanitized = {h: _safe_tag(h or f"field{i}") for i, h in enumerate(headers)}

        for row in reader:
            item = ET.Element(record_name)
            for h in headers:
                tag = sanitized[h]
                child = ET.SubElement(item, tag)
                val = row.get(h, "")
                child.text = "" if val is None else val
            raw = ET.tostring(item, encoding=encoding)
            xf.write(raw.decode(encoding))
            xf.write("\n")

        xf.write(f'</{root_name}>\n')

def main():
    p = argparse.ArgumentParser(description="Convert CSV to XML (streaming).")
    p.add_argument("input_csv", nargs="?", help="Path to input CSV file")
    p.add_argument("output_xml", nargs="?", help="Path to output XML file (e.g. salida.xml)")
    args = p.parse_args()

    input_csv = args.input_csv or input("Enter path to CSV file: ").strip()
    output_xml = args.output_xml or input("Enter desired output XML path (e.g. salida.xml): ").strip()

    if not input_csv:
        print("No input CSV path provided.")
        return
    if not output_xml:
        print("No output XML path provided.")
        return

    if not os.path.exists(input_csv):
        print(f"Input file does not exist: {os.path.abspath(input_csv)}")
        return

    csv_to_xml_stream(input_csv, output_xml)
    print(f"XML written to: {os.path.abspath(output_xml)}")

if __name__ == "__main__":
    main()