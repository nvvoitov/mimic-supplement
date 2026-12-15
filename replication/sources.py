"""Load an offline archive or cache public source tables without imputation."""
from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from datetime import datetime, timezone
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
from time import sleep
from urllib.request import Request, urlopen

import pandas as pd

CODES = dict(zip(
    ("IT.NET.USER.ZS IT.CEL.SETS.P2 SL.SRV.EMPL.ZS IT.NET.SECR.P6 TM.VAL.ICTG.ZS.UN "
     "BX.GSR.CCIS.ZS IC.BUS.NDNS.ZS GB.XPD.RSDV.GD.ZS SE.TER.CUAT.BA.ZS RQ.PER.RNK "
     "FB.ATM.TOTL.P5 FS.AST.PRVT.GD.ZS IT.NET.BBND.P2 EG.ELC.ACCS.ZS SP.URB.TOTL.IN.ZS "
     "NE.TRD.GNFS.ZS").split(),
    ("internet mobile serv_empl servers ict_import ict_export new_biz "
     "rnd bachelor reg_qual atm_density credit broadband electricity urban trade").split(),
    strict=True))

ROOT = Path(__file__).resolve().parent
CACHE = ROOT / "inputs"
ARCHIVE = {
    "NE.CON.PRVT.ZS_2010-22.json": "10b1a88db2902a1b80ee177cc086b1c2d5530391135f324ef0ea0243a42f40c1",
    "countries_2026-12-12.json": "c9acf3932785191a649cbc04c3056af4cf64a236e5c3b49d49be25ddb0440bce",
    "isoc_ec_ce_i_2022.json": "e70fb935d7059fd5fc804717baf97211d1b3a053905f889933f6049bbfb2f68c",
    "isoc_ec_ib20_2022.json": "098e25252216a01fd2df39271be7625a89f66f5f5583caab4aa9f6ac0fd2b165",
    "wb_countries_2026-06.csv": "b11d095b55d0edb002a5ee66c5e95a658268641dd16fe2400219568342cda230",
    "wb_hh_consumption_2026-06.csv": "0835a4980e5aa89287d8120f91950354d82a31e8197f2d57c1f83035c153cd8e",
    "world_bank_data_0223.csv": "630a367bb86947c55ca8e2e3a4ad964feddcd3093058bc73db7669fb47ad039b",
}

WB = "https://api.worldbank.org/v2/"
WGI = "https://www.worldbank.org/content/dam/sites/govindicators/doc/wgidataset.xlsx"
EU = "https://ec.europa.eu/eurostat/api/dissemination/statistics/1.0/data/"
SURVEYS = {"isoc_ec_ib20": "&indic_is=I_BLT12", "isoc_ec_ce_i": ""}


def args(parser):
    parser.add_argument("--inputs", type=Path, default=CACHE,
                        help="Input directory. Existing files are retained.")
    parser.add_argument("--offline", action="store_true",
                        help="Read only supplied files and never access the network.")


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def fetch(url):
    for attempt in range(3):
        try:
            req = Request(url, headers={"User-Agent": "Mozilla/5.0"})
            with urlopen(req, timeout=60) as response:
                return response.read()
        except OSError:
            if attempt == 2:
                raise
            sleep(2**attempt)


def world_bank(raw):
    data = json.loads(raw)
    if (len(data) != 2 or data[0]["pages"] != 1 or data[0]["page"] != 1
            or len(data[1]) != data[0]["total"]):
        raise ValueError(f"Unexpected or incomplete World Bank page: {str(data[0])[:120]}")
    return data[1]


def series_url(code):
    return WB + f"country/all/indicator/{code}?date=2000:2022&source=2&format=json&per_page=10000"


def countries(raw):
    result = pd.DataFrame([
        (x["id"], x["name"], x["region"]["id"], x["incomeLevel"]["id"])
        for x in world_bank(raw) if x["region"]["id"] != "NA"
    ], columns=["id", "name", "region", "incomeLevel"])
    if not result.id.is_unique or not result.name.is_unique:
        raise ValueError("Non-unique identifiers in country catalogue.")
    return result


def wdi(raw, code, identifiers):
    rows = world_bank(raw)
    if any(x["indicator"]["id"] != code for x in rows):
        raise ValueError("Unexpected WDI code for " + code)
    table = pd.DataFrame([(x["countryiso3code"], int(x["date"]), x["value"])
                          for x in rows if x["countryiso3code"] in identifiers],
                         columns=["id", "year", code])
    if table.duplicated(["id", "year"]).any() or not table[code].notna().any():
        raise ValueError("Empty or duplicated WDI series: " + code)
    return table


def wgi_ranks(raw):
    # RQ.PER.RNK was retired from WDI. Use the official WGI 2023 workbook
    # through 2022. The published Rank column has the original 0–100 scale.
    sheet = pd.read_excel(BytesIO(raw), sheet_name="RegulatoryQuality", header=None)
    header = sheet.index[sheet[1].eq("Code")].item()
    cols = sheet.columns[sheet.loc[header].eq("Rank")]
    ranks = sheet.loc[header+1:, cols].copy()
    ranks.columns = [int(year) for year in sheet.loc[header-1, cols]]
    ranks["id"] = sheet.loc[header+1:, 1].replace({"ADO": "AND", "ROM": "ROU",
                                                    "ZAR": "COD", "TMP": "TLS",
                                                    "KSV": "XKX", "WBG": "PSE"})
    out = ranks.melt(id_vars="id", var_name="year", value_name="RQ.PER.RNK").dropna()
    out["year"] = out.year.astype(int)
    if out.year.max() < 2022 or not out["RQ.PER.RNK"].between(0, 100).all():
        raise ValueError("Check the version and percentile scale of the WGI workbook.")
    return out.loc[out.year.between(2000, 2022)]


def build_panel(meta, directory):
    identifiers = set(meta.id)
    panel = meta[["id", "name"]].merge(pd.DataFrame({"year": range(2000, 2023)}), how="cross")
    downloads = {}

    def download(code):
        url = WGI if code == "RQ.PER.RNK" else series_url(code)
        raw = fetch(url)
        values = wgi_ranks(raw) if code == "RQ.PER.RNK" else wdi(raw, code, identifiers)
        print(f"{code}: {values[code].count()} values received", flush=True)
        return values, url, sha256(raw).hexdigest()

    with ThreadPoolExecutor(max_workers=3) as pool:
        for values, url, checksum in pool.map(download, CODES):
            panel = panel.merge(values, on=["id", "year"], how="left", validate="1:1")
            downloads[url] = checksum
    panel = panel.rename(columns={"name":"country"}).drop(columns="id")
    if panel.duplicated(["country", "year"]).any() or not len(panel.dropna()):
        raise ValueError("Invalid panel or no complete records.")
    target = directory / "world_bank_data.csv"
    output = panel.sort_values(["country", "year"]).to_csv(index=False)
    target.write_text(output, encoding="utf-8")
    record = {"created_utc": datetime.now(timezone.utc).isoformat(), "sources_sha256": downloads,
              "panel_sha256": digest(target)}
    (directory / "download_manifest.json").write_text(json.dumps(record, indent=2)+"\n")
    return target


@dataclass(frozen=True)
class Inputs:
    root: Path
    panel: Path
    countries: Path
    household: Path
    archive: bool

    def metadata(self):
        if self.archive:
            return pd.read_csv(self.root / "wb_countries_2026-06.csv")
        return countries(self.countries.read_bytes())

    def series(self, code, *, article=False):
        """Keep historical consumption and GDP in the same article vintage."""
        if self.archive and (article or code == "NY.GDP.MKTP.CD"):
            column = {"NE.CON.PRVT.ZS": "hh_cons_pct", "NY.GDP.MKTP.CD": "gdp_usd"}[code]
            t = pd.read_csv(self.root / "wb_hh_consumption_2026-06.csv")
            return t[["economy", "year", column]].rename(columns={"economy": "id", column: code})
        path = self.household if code == "NE.CON.PRVT.ZS" else self.root / (code + ".json")
        return wdi(path.read_bytes(), code, set(self.metadata().id))

    def hashes(self):
        if self.archive:
            return {name: digest(self.root / name) for name in ARCHIVE}
        files = [self.panel, self.household, self.countries]
        files += [self.root / f"{ds}_2022.json" for ds in SURVEYS]
        return {p.name: digest(p) for p in files if p.exists()}


def prepare(directory=CACHE, offline=False, article=False):
    directory = Path(directory)
    if all((directory / key).is_file() for key in ARCHIVE):
        mismatches = [k for k, h in ARCHIVE.items() if digest(directory / k) != h]
        if mismatches:
            raise ValueError("Archive hash mismatch: " + ", ".join(mismatches))
        print("Using verified historical inputs.", flush=True)
        return Inputs(directory, directory / "world_bank_data_0223.csv",
                      directory / "countries_2026-12-12.json",
                      directory / "NE.CON.PRVT.ZS_2010-22.json", True)

    def obtain(name, url):
        path = directory / name
        if not path.is_file():
            if offline:
                raise FileNotFoundError("Offline mode requires " + str(path))
            directory.mkdir(parents=True, exist_ok=True)
            print("Downloading", url, flush=True)
            raw = fetch(url)
            if url.startswith(WB):
                world_bank(raw)
            elif not {"dimension", "value"} <= json.loads(raw).keys():
                raise ValueError("Invalid Eurostat response")
            path.write_bytes(raw)
        return path

    print("Using unversioned inputs. Estimates can differ from the historical release.", flush=True)
    catalogue = obtain("countries.json", WB+"country?format=json&per_page=400")
    panel = directory / "world_bank_data.csv"
    if not panel.exists() and (directory / "world_bank_data_0223.csv").exists():
        panel = directory / "world_bank_data_0223.csv"
    if not panel.is_file():
        if offline:
            raise FileNotFoundError("Missing input panel in " + str(directory))
        panel = build_panel(countries(catalogue.read_bytes()), directory)
    hh = obtain("NE.CON.PRVT.ZS.json", series_url("NE.CON.PRVT.ZS"))
    if article:
        obtain("NY.GDP.MKTP.CD.json", series_url("NY.GDP.MKTP.CD"))
    else:
        for dataset, selection in SURVEYS.items():
            obtain(f"{dataset}_2022.json", EU+dataset+
                   "?lang=en&time=2022&unit=PC_IND&ind_type=IND_TOTAL"+selection)
    return Inputs(directory, panel, catalogue, hh, False)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    args(parser)
    cli = parser.parse_args()
    prepare(cli.inputs, cli.offline)
    prepare(cli.inputs, cli.offline, article=True)
