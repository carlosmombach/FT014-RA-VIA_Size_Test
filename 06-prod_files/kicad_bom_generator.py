#!/usr/bin/env python3
import csv
import sys

# Cabeçalhos das saídas
OUTPUT_POS_BOM = [
    "Ref",
    "Footprint_size",
    "Package",
    "PosX",
    "PosY",
    "Side",
    "Rot",
    "FT_PN",
    "Offset",
    "Mounting",
    "Final Rotation",
]

OUTPUT_BOM_GROUPED = [
    "FT-PN",
    "Qty",
    "Reference",
    "Descrição-FT",
    "Footprint_Size",
    "Side",
    "Mounting",
]

OUTPUT_COMPRAS = [
    "Qty",
    "Value",
    "FT-PN",
    "Descrição-FT",
    "Fabricante",
    "PN Fabricante",
    "Footprint_Size",
    "Digikey-PN",
    "Mouser-PN",
    "PN Completo",
    "Equivalente1",
    "Equivalente2",
    "Equivalente3",
    "Equivalente4",
    "Equivalente5",
    "PN Crítico",
    "Observações",
    "Reference",
]


def parse_float(v):
    """Converte string em float, aceita vírgula ou ponto, retorna 0 em erro."""
    if v is None:
        return 0.0
    s = str(v).replace(",", ".").strip()
    if s == "":
        return 0.0
    try:
        return float(s)
    except Exception:
        return 0.0


def ler_csv_com_problemas(path):
    """
    Lê CSV no formato que você enviou (campos vazios, etc.)
    e devolve uma lista de dicts: [{coluna: valor, ...}, ...]
    """
    with open(path, "r", encoding="utf-8-sig", newline="") as f:
        rows = list(csv.reader(f, delimiter=",", quotechar='"',
                               skipinitialspace=True))
        if not rows:
            return []
        header = rows[0]
        data = []
        for row in rows[1:]:
            data.append(dict(zip(header, row)))
        return data


def quote_text(s):
    """
    Garante que será tratado como texto.
    Volta algo tipo: "0402" (com aspas dentro do campo).
    """
    if s is None:
        s = ""
    s = str(s).strip()
    if s == "":
        return ""
    return f"\"{s}\""


# ----------------------------------------------------------------------
#  Saída 1: POS + BOM (por Ref / Reference)
# ----------------------------------------------------------------------

def gerar_pos_bom(pos_rows, bom_rows, out_path):
    # Mapa ref -> linha da BOM
    bom_por_ref = {}
    for row in bom_rows:
        refs_str = (row.get("Reference") or "").replace(",", " ")
        for ref in refs_str.split():
            bom_por_ref[ref.strip()] = row

    with open(out_path, "w", encoding="utf-8", newline="") as f:
        writer = csv.writer(f, delimiter=",")
        writer.writerow(OUTPUT_POS_BOM)

        for pos in pos_rows:
            ref = (pos.get("Ref") or "").strip()
            if not ref:
                continue

            bom = bom_por_ref.get(ref, {})

            # Footprint_size da BOM, como texto
            footprint_size = quote_text(bom.get("Footprint_Size", ""))

            package = (pos.get("Package") or "").strip()
            ft_pn = (bom.get("FT-PN") or "").strip()
            offset_raw = (bom.get("Offset") or "0").strip()
            mounting = (bom.get("Mounting") or "").strip()
            rot_raw = (pos.get("Rot") or "0").strip()

            rot_val = parse_float(rot_raw)
            offset_val = parse_float(offset_raw)
            final_val = rot_val + offset_val

            # Ângulos inteiros
            rot_out = str(int(round(rot_val)))
            final_out = str(int(round(final_val)))

            writer.writerow([
                ref,
                footprint_size,
                package,
                (pos.get("PosX") or "").strip(),
                (pos.get("PosY") or "").strip(),
                (pos.get("Side") or "").strip(),
                rot_out,
                ft_pn,
                offset_raw,
                mounting,
                final_out,
            ])

    print(f"✔ Planilha POS+BOM gerada: {out_path}")


# ----------------------------------------------------------------------
#  Saída 2: BOM agrupada por FT-PN (engenharia)
# ----------------------------------------------------------------------

def gerar_bom_agrupada(bom_rows, pos_rows, out_path):
    # Mapa ref -> side (top/bottom) vindo da POS
    side_por_ref = {}
    for pos in pos_rows:
        r = (pos.get("Ref") or "").strip()
        s = (pos.get("Side") or "").strip()
        if r:
            side_por_ref[r] = s

    grupos = {}          # ftpn -> dados agregados
    ordem_fts = []       # para preservar ordem de 1ª aparição
    linhas_ftpn_vazio = []

    for row in bom_rows:
        ftpn = (row.get("FT-PN") or "").strip()
        qty_str = (row.get("Qty") or "0").strip()
        refs_str = (row.get("Reference") or "").replace(",", " ")
        refs = [r for r in refs_str.split() if r]

        try:
            qty_val = int(qty_str)
        except Exception:
            qty_val = len(refs) if refs else 1

        if ftpn == "":
            linhas_ftpn_vazio.append((row, qty_val, refs))
            continue

        if ftpn not in grupos:
            grupos[ftpn] = {
                "qty": 0,
                "refs": [],
                "descricao": "",
                "fp_size": "",
                "mounting": "",
                "sides": set(),
            }
            ordem_fts.append(ftpn)

        g = grupos[ftpn]
        g["qty"] += qty_val
        g["refs"].extend(refs)

        desc = (row.get("Descrição-FT") or "").strip()
        if not g["descricao"] and desc:
            g["descricao"] = desc

        fp = (row.get("Footprint_Size") or "").strip()
        if not g["fp_size"] and fp:
            g["fp_size"] = fp

        m = (row.get("Mounting") or "").strip()
        if not g["mounting"] and m:
            g["mounting"] = m

        for r in refs:
            s = side_por_ref.get(r, "").strip()
            if s:
                g["sides"].add(s)

    with open(out_path, "w", encoding="utf-8", newline="") as f:
        writer = csv.writer(f, delimiter=",")
        writer.writerow(OUTPUT_BOM_GROUPED)

        # Agrupados
        for ftpn in ordem_fts:
            g = grupos[ftpn]
            refs_joined = ", ".join(g["refs"])
            sides_joined = " / ".join(sorted(g["sides"])) if g["sides"] else ""
            fp_out = quote_text(g["fp_size"])

            writer.writerow([
                ftpn,
                str(g["qty"]),
                refs_joined,
                g["descricao"],
                fp_out,
                sides_joined,
                g["mounting"],
            ])

        # FT-PN vazio (sem agrupamento)
        for row, qty_val, refs in linhas_ftpn_vazio:
            refs_joined = ", ".join(refs)
            desc = (row.get("Descrição-FT") or "").strip()
            fp = quote_text((row.get("Footprint_Size") or "").strip())
            m = (row.get("Mounting") or "").strip()

            sides = set()
            for r in refs:
                s = side_por_ref.get(r, "").strip()
                if s:
                    sides.add(s)
            sides_joined = " / ".join(sorted(sides)) if sides else ""

            writer.writerow([
                "",                        # FT-PN vazio
                str(qty_val),
                refs_joined,
                desc,
                fp,
                sides_joined,
                m,
            ])

    print(f"✔ Planilha BOM agrupada gerada: {out_path}")

    if linhas_ftpn_vazio:
        print(
            f"⚠ Atenção: há {len(linhas_ftpn_vazio)} linha(s) na BOM com FT-PN vazio; "
            f"elas foram mantidas sem agrupamento na saída."
        )


# ----------------------------------------------------------------------
#  Saída 3: BOM para Compras
# ----------------------------------------------------------------------

def gerar_bom_compras(bom_rows, out_path):
    grupos = {}
    ordem_fts = []
    linhas_ftpn_vazio = []

    for row in bom_rows:
        ftpn = (row.get("FT-PN") or "").strip()
        qty_str = (row.get("Qty") or "0").strip()
        refs_str = (row.get("Reference") or "").replace(",", " ")
        refs = [r for r in refs_str.split() if r]

        try:
            qty_val = int(qty_str)
        except Exception:
            qty_val = len(refs) if refs else 1

        if ftpn == "":
            linhas_ftpn_vazio.append((row, qty_val, refs))
            continue

        if ftpn not in grupos:
            grupos[ftpn] = {
                "qty": 0,
                "refs": [],
                "value": "",
                "descricao_ft": "",
                "fabricante": "",
                "pn_fab": "",
                "fp_size": "",
                "digikey": "",
                "mouser": "",
                "pn_completo": "",
                "eq1": "",
                "eq2": "",
                "eq3": "",
                "eq4": "",
                "eq5": "",
                "pn_critico": "",
                "obs": "",
            }
            ordem_fts.append(ftpn)

        g = grupos[ftpn]
        g["qty"] += qty_val
        g["refs"].extend(refs)

        def first(field, key):
            val = (row.get(field) or "").strip()
            if not g[key] and val:
                g[key] = val

        first("Value", "value")
        first("Descrição-FT", "descricao_ft")
        first("Fabricante", "fabricante")      # pode não existir -> fica vazio
        first("PN Fabricante", "pn_fab")
        first("Footprint_Size", "fp_size")
        first("Digikey-PN", "digikey")
        first("Mouser-PN", "mouser")
        first("PN Completo", "pn_completo")
        first("Equivalente1", "eq1")
        first("Equivalente2", "eq2")
        first("Equivalente3", "eq3")
        first("Equivalente4", "eq4")
        first("Equivalente5", "eq5")
        first("PN Crítico", "pn_critico")
        first("Observações", "obs")

    with open(out_path, "w", encoding="utf-8", newline="") as f:
        writer = csv.writer(f, delimiter=",")
        writer.writerow(OUTPUT_COMPRAS)

        # Grupos com FT-PN
        for ftpn in ordem_fts:
            g = grupos[ftpn]
            refs_joined = ", ".join(g["refs"])
            fp_out = quote_text(g["fp_size"])

            writer.writerow([
                str(g["qty"]),
                g["value"],
                ftpn,
                g["descricao_ft"],
                g["fabricante"],
                g["pn_fab"],
                fp_out,
                g["digikey"],
                g["mouser"],
                g["pn_completo"],
                g["eq1"],
                g["eq2"],
                g["eq3"],
                g["eq4"],
                g["eq5"],
                g["pn_critico"],
                g["obs"],
                refs_joined,
            ])

        # Linhas com FT-PN vazio (sem agrupamento)
        for row, qty_val, refs in linhas_ftpn_vazio:
            refs_joined = ", ".join(refs)
            fp_out = quote_text((row.get("Footprint_Size") or "").strip())

            writer.writerow([
                str(qty_val),
                (row.get("Value") or "").strip(),
                "",  # FT-PN vazio
                (row.get("Descrição-FT") or "").strip(),
                (row.get("Fabricante") or "").strip(),
                (row.get("PN Fabricante") or "").strip(),
                fp_out,
                (row.get("Digikey-PN") or "").strip(),
                (row.get("Mouser-PN") or "").strip(),
                (row.get("PN Completo") or "").strip(),
                (row.get("Equivalente1") or "").strip(),
                (row.get("Equivalente2") or "").strip(),
                (row.get("Equivalente3") or "").strip(),
                (row.get("Equivalente4") or "").strip(),
                (row.get("Equivalente5") or "").strip(),
                (row.get("PN Crítico") or "").strip(),
                (row.get("Observações") or "").strip(),
                refs_joined,
            ])

    print(f"✔ Planilha para Compras gerada: {out_path}")

    if linhas_ftpn_vazio:
        print(
            f"⚠ Atenção: há {len(linhas_ftpn_vazio)} linha(s) na BOM com FT-PN vazio; "
            f"elas foram mantidas sem agrupamento na planilha de Compras."
        )


# ----------------------------------------------------------------------
#  main
# ----------------------------------------------------------------------

def main():
    if len(sys.argv) != 6:
        print(
            "Uso: python3 kicad_merge.py "
            "POS.csv BOM.csv SAIDA_POS.csv SAIDA_BOM_GRP.csv SAIDA_COMPRAS.csv"
        )
        sys.exit(1)

    pos_csv = sys.argv[1]
    bom_csv = sys.argv[2]
    out_pos_bom = sys.argv[3]
    out_bom_grp = sys.argv[4]
    out_compras = sys.argv[5]

    pos_rows = ler_csv_com_problemas(pos_csv)
    bom_rows = ler_csv_com_problemas(bom_csv)

    if not pos_rows:
        print(f"Erro: não consegui ler POS: {pos_csv}")
        sys.exit(1)
    if not bom_rows:
        print(f"Erro: não consegui ler BOM: {bom_csv}")
        sys.exit(1)

    gerar_pos_bom(pos_rows, bom_rows, out_pos_bom)
    gerar_bom_agrupada(bom_rows, pos_rows, out_bom_grp)
    gerar_bom_compras(bom_rows, out_compras)


if __name__ == "__main__":
    main()
