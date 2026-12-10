"""Descarga las tres fuentes en datasets/ y verifica que coinciden con las usadas en el proyecto.

    python scripts/download_data.py                # todo (unos 10 GB)
    python scripts/download_data.py transfermarkt  # solo una fuente: transfermarkt | openfootballbase | meteostat
    python scripts/download_data.py --verify       # solo comprobar checksums de lo ya descargado

Transfermarkt se descarga de Kaggle y necesita credenciales: variables KAGGLE_USERNAME y KAGGLE_KEY
(o ~/.kaggle/kaggle.json). Es idempotente: lo que ya está descargado y es válido no se vuelve a bajar.
"""
import argparse
import hashlib
import shutil
import sys
import tarfile
from pathlib import Path
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parent.parent
DATASETS = ROOT / 'datasets'
CHECKSUMS = Path(__file__).resolve().parent / 'checksums.sha256'

KAGGLE_DATASET = 'davidcariboo/player-scores'
TRANSFERMARKT_FILES = ['games.csv', 'appearances.csv', 'players.csv', 'clubs.csv', 'competitions.csv']

OFB_URL = ('https://github.com/florentfougeres/OpenFootballBase-Data/releases/download/'
           'data-1.45.3/openfootballbase-data.tar.gz')
OFB_SHA256 = 'b98b5444facf7c07926c0d53edab7cf0d7a3d47d457452c37426c8d15c05587a'

METEOSTAT_URL = 'https://data.meteostat.net'
# Años con partidos en Transfermarkt
METEOSTAT_YEARS = [2006, 2008, 2010] + list(range(2012, 2027))


def sha256(path):
    h = hashlib.sha256()
    with path.open('rb') as f:
        while chunk := f.read(1 << 20):
            h.update(chunk)
    return h.hexdigest()


def fetch(url, dest):
    """Descarga a un .part y renombra al terminar, para no dejar archivos a medias."""
    dest.parent.mkdir(parents=True, exist_ok=True)
    part = dest.with_name(dest.name + '.part')
    print(f'  descargando {url}', flush=True)
    with urlopen(url, timeout=120) as resp, part.open('wb') as f:
        total = int(resp.headers.get('Content-Length') or 0)
        if total and total > shutil.disk_usage(dest.parent).free:
            raise OSError('espacio en disco insuficiente')
        done = 0
        while chunk := resp.read(1 << 20):
            f.write(chunk)
            done += len(chunk)
        if total and done != total:
            part.unlink()
            raise OSError('descarga incompleta')
    part.replace(dest)


def is_parquet(path):
    if not path.is_file() or path.stat().st_size < 12:
        return False
    with path.open('rb') as f:
        head = f.read(4)
        f.seek(-4, 2)
        return head == b'PAR1' and f.read(4) == b'PAR1'


def transfermarkt():
    dest = DATASETS / 'transfer'
    if all((dest / name).exists() for name in TRANSFERMARKT_FILES):
        print('Transfermarkt: ya descargado')
        return
    import kagglehub
    print(f'Transfermarkt: Kaggle {KAGGLE_DATASET}')
    src = Path(kagglehub.dataset_download(KAGGLE_DATASET))
    dest.mkdir(parents=True, exist_ok=True)
    for name in TRANSFERMARKT_FILES:
        shutil.copy2(src / name, dest / name)


def openfootballbase():
    dest = DATASETS / 'openfootballbase'
    if (dest / 'manifest.json').exists():
        print('OpenFootballBase: ya descargado')
        return
    print('OpenFootballBase: release data-1.45.3')
    tar = dest / 'openfootballbase-data.tar.gz'
    if not tar.exists() or sha256(tar) != OFB_SHA256:
        fetch(OFB_URL, tar)
    if sha256(tar) != OFB_SHA256:
        sys.exit('OpenFootballBase: el checksum no coincide con la release esperada')
    with tarfile.open(tar) as t:
        t.extractall(dest, filter='data')


def meteostat():
    print('Meteostat: catálogo de estaciones y datos horarios')
    for rel in ['stations.parquet'] + [f'hourly/{y}.parquet' for y in METEOSTAT_YEARS]:
        dest = DATASETS / 'meteostat' / rel
        if is_parquet(dest):
            continue
        fetch(f'{METEOSTAT_URL}/{rel}', dest)
        if not is_parquet(dest):
            dest.unlink()
            sys.exit(f'Meteostat: {rel} no es un Parquet válido; vuelve a ejecutar el script')


def verify():
    """Compara con los checksums de la ejecución de referencia. Devuelve el número de diferencias."""
    diffs = 0
    for line in CHECKSUMS.read_text().splitlines():
        expected, rel = line.split(maxsplit=1)
        path = DATASETS / rel
        if not path.exists():
            print(f'  FALTA     {rel}')
            diffs += 1
        elif sha256(path) != expected:
            print(f'  DISTINTO  {rel}')
            diffs += 1
    if diffs:
        print(f'{diffs} archivo(s) difieren de la versión de referencia. Transfermarkt (Kaggle) y el año '
              'en curso de Meteostat se actualizan con frecuencia: el ETL funcionará, pero las cifras '
              'pueden variar ligeramente.')
    else:
        print('Todos los archivos coinciden con la versión de referencia.')
    return diffs


SOURCES = {'transfermarkt': transfermarkt, 'openfootballbase': openfootballbase, 'meteostat': meteostat}


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('sources', nargs='*', choices=list(SOURCES), default=[])
    parser.add_argument('--verify', action='store_true', help='solo verificar checksums')
    args = parser.parse_args()
    if not args.verify:
        for name in args.sources or SOURCES:
            SOURCES[name]()
    verify()


if __name__ == '__main__':
    main()
