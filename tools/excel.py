# Fuente de reserva: el Excel oficial que el Geoportal de Hidrocarburos publica cada hora.
# Se usa cuando la API no responde (desde el 2-12-2026 su servidor nuevo no acepta conexiones de GitHub).
#   python tools/excel.py <fichero.xls> <salida.json>   -> misma forma que la respuesta de la API
#   python tools/excel.py ids <api.json>                -> regenera data/ids.json (códigos que el Excel no trae)
import hashlib, json, os, sys, unicodedata

RAIZ = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
IDS = os.path.join(RAIZ, 'data', 'ids.json')
PRECIOS = ['Precio Gasolina 95 E5', 'Precio Gasoleo A', 'Precio Gasolina 98 E5', 'Precio Gases licuados del petróleo']


def llave(s):
    s = unicodedata.normalize('NFD', str(s))
    return ' '.join(''.join(c for c in s if not unicodedata.combining(c)).lower().split())


def sitio(lat, lon):
    return '|'.join(f"{float(str(v).replace(',', '.')):.4f}" for v in (lat, lon))


def ids(api):
    lista = json.load(open(api, encoding='utf-8'))['ListaEESSPrecio']
    mun, est = {}, {}
    for e in lista:
        mun[llave(e['Provincia']) + '|' + llave(e['Municipio'])] = [e['IDProvincia'], e['IDMunicipio'], e['Municipio']]
        est.setdefault(sitio(e['Latitud'], e['Longitud (WGS84)']) + '|' + llave(e['Dirección']), []).append(e['IDEESS'])
    json.dump({'mun': mun, 'est': est}, open(IDS, 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'), sort_keys=True)
    print(f'{len(mun)} municipios, {len(est)} gasolineras')


def convertir(xls, salida):
    import xlrd
    tabla = json.load(open(IDS, encoding='utf-8'))
    prov = {k.split('|')[0]: v[0] for k, v in tabla['mun'].items()}
    h = xlrd.open_workbook(xls, logfile=sys.stderr).sheet_by_index(0)
    fecha = str(h.cell_value(0, 1)).strip()
    fila0 = next(i for i in range(12) if llave(h.cell_value(i, 0)) == 'provincia')
    col = {llave(v): i for i, v in enumerate(h.row_values(fila0))}
    out, nuevas, sin_mun = [], 0, 0
    for i in range(fila0 + 1, h.nrows):
        f = h.row_values(i)
        v = lambda nombre: str(f[col[llave(nombre)]]).strip()
        if not v('Provincia') or not v('Latitud') or not v('Longitud'):
            continue
        m = tabla['mun'].get(llave(v('Provincia')) + '|' + llave(v('Municipio')))
        if not m:  # municipio que antes no tenía gasolineras: código propio y estable
            sin_mun += 1
            m = [prov.get(llave(v('Provincia')), ''), 'x' + hashlib.sha1(llave(v('Provincia') + v('Municipio')).encode()).hexdigest()[:8], v('Municipio').title()]
        s = sitio(v('Latitud'), v('Longitud')) + '|' + llave(v('Dirección'))
        libres = tabla['est'].get(s)  # dos gasolineras pueden compartir sitio y dirección: se reparten los códigos en orden
        if libres:
            ident = libres.pop(0)
        else:
            nuevas += 1
            ident = 'x' + hashlib.sha1((s + (str(i) if libres == [] else '')).encode()).hexdigest()[:8]
        e = {'IDEESS': ident, 'IDProvincia': m[0], 'IDMunicipio': m[1], 'Provincia': v('Provincia'), 'Municipio': m[2],
             'Localidad': v('Localidad'), 'C.P.': v('Código postal'), 'Dirección': v('Dirección'), 'Latitud': v('Latitud'),
             'Longitud (WGS84)': v('Longitud'), 'Rótulo': v('Rótulo'), 'Tipo Venta': v('Tipo venta'), 'Horario': v('Horario')}
        for p in PRECIOS:
            e[p] = v(p.replace('Gasoleo', 'Gasóleo'))
        out.append(e)
    json.dump({'Fecha': fecha, 'ListaEESSPrecio': out, 'ResultadoConsulta': 'OK'}, open(salida, 'w', encoding='utf-8'), ensure_ascii=False)
    print(f'Excel oficial del {fecha}: {len(out)} gasolineras ({nuevas} sin código conocido, {sin_mun} en municipios nuevos)')


if sys.argv[1] == 'ids':
    ids(sys.argv[2])
else:
    convertir(sys.argv[1], sys.argv[2])
