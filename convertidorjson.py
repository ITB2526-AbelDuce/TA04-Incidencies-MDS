import os
import json
import xml.etree.ElementTree as ET

def xml_a_json(xml_file, json_file="incidencies.json"):
    # 1. Verificar si el archivo XML existe
    if not os.path.exists(xml_file):
        print(f"⚠️ El archivo '{xml_file}' no existe. Verifica la ruta o el nombre.")
        return

    try:
        tree = ET.parse(xml_file)
        root = tree.getroot()
    except ET.ParseError as e:
        print(f"❌ Error al analizar el XML: {e}")
        return
    except Exception as e:
        print(f"❌ Error inesperado al abrir el XML: {e}")
        return

    # 2. Extraer incidencias desde <registro>
    nuevas_incidencies = []
    for idx, reg in enumerate(root.findall("registro"), start=1):
        incidencia = {}
        for campo in reg:
            # Evitar errores si el campo está vacío o None
            valor = campo.text.strip() if campo.text else ""
            incidencia[campo.tag] = valor
        # Validar que al menos tenga un identificador único
        if "Marca_de_temps" not in incidencia or incidencia["Marca_de_temps"] == "":
            incidencia["Marca_de_temps"] = f"registro_{idx}"  # ID de respaldo
        nuevas_incidencies.append(incidencia)

    if not nuevas_incidencies:
        print("⚠️ No se han encontrado registros en el XML.")
        return

    print(f"🔍 Se han detectado {len(nuevas_incidencies)} registros en el XML.")

    # 3. Guardar en JSON con control de errores
    try:
        if not os.path.exists(json_file):
            with open(json_file, "w", encoding="utf-8") as f:
                json.dump(nuevas_incidencies, f, indent=4, ensure_ascii=False)
            print(f"✅ Archivo '{json_file}' creado con {len(nuevas_incidencies)} incidencias.")
        else:
            print(f"📁 El archivo '{json_file}' ya existe.")
            opcio = input("¿Quieres sobreescribir (S) o añadir (A)? ").strip().upper()

            if opcio == "S":
                with open(json_file, "w", encoding="utf-8") as f:
                    json.dump(nuevas_incidencies, f, indent=4, ensure_ascii=False)
                print(f"✅ Archivo '{json_file}' sobrescrito con {len(nuevas_incidencies)} incidencias.")
            elif opcio == "A":
                try:
                    with open(json_file, "r", encoding="utf-8") as f:
                        existents = json.load(f)
                except json.JSONDecodeError:
                    print("⚠️ El archivo JSON estaba corrupto, se sobrescribirá.")
                    existents = []

                # Evitar duplicados usando Marca_de_temps como clave
                incidencies_dict = {inc.get("Marca_de_temps", f"registro_{i}"): inc for i, inc in enumerate(existents)}
                nuevos_agregados = 0
                for inc in nuevas_incidencies:
                    clave = inc.get("Marca_de_temps", "")
                    if clave not in incidencies_dict:
                        incidencies_dict[clave] = inc
                        nuevos_agregados += 1

                incidencies_final = list(incidencies_dict.values())

                with open(json_file, "w", encoding="utf-8") as f:
                    json.dump(incidencies_final, f, indent=4, ensure_ascii=False)

                print(f"✅ Se han añadido {nuevos_agregados} nuevas incidencias. Total: {len(incidencies_final)}.")
            else:
                print("❌ Opción no válida. No se ha realizado ningún cambio.")
    except Exception as e:
        print(f"❌ Error al escribir el archivo JSON: {e}")

# 🔧 Indica aquí tu archivo XML
xml_a_json("/home/abel.duce.7e9/Baixades/incidencies.xml")
