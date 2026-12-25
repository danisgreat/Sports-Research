"""Where each team is based and where each ground is: params/places.csv (sport, kind, key, from, to, city, lat, lon, alt_m, tz).

    python build_places.py CITIES1000_TXT      # GeoNames dump, https://download.geonames.org/export/dump/cities1000.zip (CC BY 4.0)

City centre stands in for the ground; altitude is GeoNames' digital elevation value for that point.
"""
import csv, math, sys, unicodedata
from pathlib import Path

HERE = Path(__file__).resolve().parent
norm = lambda s: "".join(c for c in unicodedata.normalize("NFKD", str(s)) if not unicodedata.combining(c)).lower().strip()

US = """Atlanta Hawks=Atlanta GA|Boston Celtics=Boston MA|Brooklyn Nets=Brooklyn NY|New Jersey Nets=Newark NJ|Charlotte Hornets=Charlotte NC|Charlotte Bobcats=Charlotte NC|
Chicago Bulls=Chicago IL|Cleveland Cavaliers=Cleveland OH|Dallas Mavericks=Dallas TX|Denver Nuggets=Denver CO|Detroit Pistons=Detroit MI|Golden State Warriors=San Francisco CA|
Houston Rockets=Houston TX|Indiana Pacers=Indianapolis IN|LA Clippers=Los Angeles CA|Los Angeles Lakers=Los Angeles CA|Memphis Grizzlies=Memphis TN|Miami Heat=Miami FL|
Milwaukee Bucks=Milwaukee WI|Minnesota Timberwolves=Minneapolis MN|New Orleans Pelicans=New Orleans LA|New Orleans Hornets=New Orleans LA|New York Knicks=Manhattan NY|
Oklahoma City Thunder=Oklahoma City OK|Orlando Magic=Orlando FL|Philadelphia 76ers=Philadelphia PA|Phoenix Suns=Phoenix AZ|Portland Trail Blazers=Portland OR|
Sacramento Kings=Sacramento CA|San Antonio Spurs=San Antonio TX|Toronto Raptors=Toronto CA|Utah Jazz=Salt Lake City UT|Washington Wizards=Washington DC|
Minnesota Lynx=Minneapolis MN|Phoenix Mercury=Phoenix AZ|New York Liberty=Brooklyn NY|Connecticut Sun=Norwich CT|Atlanta Dream=Atlanta GA|Indiana Fever=Indianapolis IN|Seattle Storm=Seattle WA|
Chicago Sky=Chicago IL|Los Angeles Sparks=Los Angeles CA|Washington Mystics=Washington DC|Dallas Wings=Arlington TX|Las Vegas Aces=Las Vegas NV|Tulsa Shock=Tulsa OK|San Antonio Silver Stars=San Antonio TX|
San Antonio Stars=San Antonio TX|Golden State Valkyries=San Francisco CA|Toronto Tempo=Toronto CA|Portland Fire=Portland OR"""
NBL = """Perth Wildcats=Perth AU|Sydney Kings=Sydney AU|Adelaide 36ers=Adelaide AU|New Zealand Breakers=Auckland NZ|Cairns Taipans=Cairns AU|Melbourne United=Melbourne AU|Illawarra Hawks=Wollongong AU|
Brisbane Bullets=Brisbane AU|South East Melbourne Phoenix=Melbourne AU|Tasmania JackJumpers=Hobart AU|Townsville Crocodiles=Townsville AU|Melbourne Tigers=Melbourne AU|Wollongong Hawks=Wollongong AU"""
NFL = """ATL=Atlanta GA|CHI=Chicago IL|CLE=Cleveland OH|GB=Green Bay WI|IND=Indianapolis IN|JAX=Jacksonville FL|LA=Los Angeles CA|NO=New Orleans LA|NYJ=Newark NJ|PHI=Philadelphia PA|SEA=Seattle WA|TB=Tampa FL|
TEN=Nashville TN|WAS=Washington DC|DEN=Denver CO|BAL=Baltimore MD|BUF=Buffalo NY|CAR=Charlotte NC|CIN=Cincinnati OH|DET=Detroit MI|KC=Kansas City MO|MIA=Miami FL|MIN=Minneapolis MN|NE=Boston MA|NYG=Newark NJ|
SF=San Jose CA|DAL=Arlington TX|LAC=Los Angeles CA|LV=Las Vegas NV|PIT=Pittsburgh PA|ARI=Glendale AZ|HOU=Houston TX"""
NFL_MOVES = [("LA", "", "2015-12-31", "St. Louis MO"), ("LA", "2016-01-01", "", "Los Angeles CA"), ("LAC", "", "2017-01-31", "San Diego CA"), ("LAC", "2017-02-01", "", "Los Angeles CA"),
             ("LV", "", "2020-01-31", "Oakland CA"), ("LV", "2020-02-01", "", "Las Vegas NV")]
MLB_PARKS = """LOS03=Los Angeles CA|HOU03=Houston TX|NYC21=The Bronx NY|SFO03=San Francisco CA|MIL06=Milwaukee WI|CLE08=Cleveland OH|PHI13=Philadelphia PA|STL10=St. Louis MO|CHI11=Chicago IL|SAN02=San Diego CA|BOS07=Boston MA|
WAS11=Washington DC|KAN06=Kansas City MO|DET05=Detroit MI|NYC20=Queens NY|BAL12=Baltimore MD|PHO01=Phoenix AZ|MIN04=Minneapolis MN|PIT08=Pittsburgh PA|SEA03=Seattle WA|ANA01=Anaheim CA|CHI12=Chicago IL|DEN02=Denver CO|
CIN09=Cincinnati OH|STP01=St. Petersburg FL|TOR02=Toronto CA|OAK01=Oakland CA|MIA02=Miami FL|ARL02=Arlington TX|ARL03=Arlington TX|ATL03=Marietta GA|ATL02=Atlanta GA|MIA01=Miami FL|SAC01=Sacramento CA|TAM02=Tampa FL|
BUF05=Buffalo NY|DUN01=Dunedin FL|MEX02=Mexico City MX|LAS02=Las Vegas NV|SJU01=San Juan PR|TOK01=Tokyo JP|LON01=London GB|WIL02=Williamsport PA|MNT01=Monterrey MX"""
AFL_V = """M.C.G.=Melbourne|Docklands=Melbourne|Adelaide Oval=Adelaide|Gabba=Brisbane|Perth Stadium=Perth|Carrara=Gold Coast|Subiaco=Perth|S.C.G.=Sydney|Kardinia Park=Geelong|Sydney Showground=Sydney|IKON Park=Melbourne|Football Park=Adelaide|
York Park=Launceston|Manuka Oval=Canberra|Mission Whitten Oval=Melbourne|Fremantle Oval=Perth|Bellerive Oval=Hobart|GMHBA Stadium=Geelong|Casey Fields=Melbourne|People First Stadium=Gold Coast|Norwood Oval=Adelaide|Victoria Park=Melbourne|
RSEA Park=Melbourne|Henson Park=Sydney|Mineral Resources Park=Perth|Alberton Oval=Adelaide|Brighton Homes Arena=Brisbane|Stadium Australia=Sydney|Marrara Oval=Darwin|Swinburne Centre=Melbourne|Arden Street Oval=Melbourne|Windy Hill=Melbourne|
Unley Oval=Adelaide|Markscon Stadium=Melbourne|Blacktown ISP=Sydney|Eureka Stadium=Ballarat|Cazaly's Stadium=Cairns|Corroboree Group Oval Manuka=Canberra|Traeger Park=Alice Springs|North Hobart Oval=Hobart|UTAS Stadium=Launceston|Hickey Park=Brisbane|
Marvel Stadium=Melbourne|Sullivan Logistics Stadium=Perth|Great Barrier Reef Arena=Mackay|Mars Stadium=Ballarat|TIO Stadium=Darwin|Optus Stadium=Perth|Cockburn ARC Oval=Perth|South Pine Sports Complex=Brisbane|North Sydney Oval=Sydney|Olympic Park Oval=Melbourne|
Moreton Bay Central Sports Complex=Brisbane|ENGIE Stadium=Sydney|Cazalys Stadium=Cairns|Barossa Park=Adelaide|Kennedy Community Centre=Melbourne|MCG=Melbourne|SCG=Sydney|Richmond Oval=Adelaide|Thebarton Oval=Adelaide|TIO Traeger Park=Alice Springs"""
AFL_T = """Collingwood=Melbourne|Carlton=Melbourne|Essendon=Melbourne|Richmond=Melbourne|Hawthorn=Melbourne|Melbourne=Melbourne|North Melbourne=Melbourne|St Kilda=Melbourne|Western Bulldogs=Melbourne|Geelong=Geelong|Adelaide=Adelaide|Port Adelaide=Adelaide|
West Coast=Perth|Fremantle=Perth|Sydney=Sydney|Greater Western Sydney=Sydney|GWS Giants=Sydney|GWS=Sydney|Brisbane Lions=Brisbane|Brisbane=Brisbane|Gold Coast=Gold Coast"""
RU_T = """Crusaders=Christchurch NZ|Chiefs=Hamilton NZ|Hurricanes=Wellington NZ|Brumbies=Canberra AU|Blues=Auckland NZ|Queensland Reds=Brisbane AU|New South Wales Waratahs=Sydney AU|Highlanders=Dunedin NZ|Western Force=Perth AU|Melbourne Rebels=Melbourne AU|
Stormers=Cape Town ZA|Bulls=Pretoria ZA|Sharks=Durban ZA|Lions=Johannesburg ZA|Cheetahs=Bloemfontein ZA|Sunwolves=Tokyo JP|Jaguares=Buenos Aires AR|Moana Pasifika=Auckland NZ|Fijian Drua=Suva FJ|Southern Kings=Port Elizabeth ZA|
Leinster=Dublin IE|Glasgow Warriors=Glasgow GB|Munster=Limerick IE|Ulster=Belfast GB|Ospreys=Swansea GB|Edinburgh=Edinburgh GB|Scarlets=Llanelli GB|Connacht=Gaillimh IE|Dragons=Newport GB|Cardiff Blues=Cardiff GB|Cardiff Rugby=Cardiff GB|
Benetton Treviso=Treviso IT|Benetton=Treviso IT|Zebre=Parma IT|Zebre Parma=Parma IT|Aironi=Viadana IT"""
CURRIE = """Blue Bulls=Pretoria|Bulls XV=Pretoria|Golden Lions=Johannesburg|Free State Cheetahs=Bloemfontein|Griquas=Kimberley|Leopards=Potchefstroom|Griffons=Welkom|Pumas=Mbombela|Western Province=Cape Town|
Stormers XXIII=Cape Town|Natal Sharks=Durban|Sharks (Currie Cup)=Durban|Sharks XV=Durban|Eastern Province Kings=Port Elizabeth|Boland Cavaliers=Wellington"""
SOC = {"BO": """The Strongest=La Paz|Club Bolivar=La Paz|Oriente Petrolero=Santa Cruz de la Sierra|Nacional Potosi=Potosi|Club Blooming=Santa Cruz de la Sierra|Jorge Wilstermann=Cochabamba|Club San Jose=Oruro|Real Potosi=Potosi|Guabira=Montero|Club Aurora=Cochabamba|
Universitario Sucre=Sucre|Sport Boys Warnes=Warnes|Royal Pari=Santa Cruz de la Sierra|Always Ready=El Alto|Club Petrolero De Tarija=Tarija|Real Santa Cruz=Santa Cruz de la Sierra|Real Tomayapo=Tarija|Universitario de Vinto=Cochabamba|Municipal Vinto=Cochabamba|
Club Destroyers=Santa Cruz de la Sierra|La Paz FC=La Paz|Gualberto Villarroel SJ=Oruro|San Antonio De Bulo Bulo=Cochabamba|Universitario Cobija=Cobija|Ciclon=Tarija|Libertad=Santa Cruz de la Sierra|Club Vaca Diez De Pando=Cobija|Municipal Real Mamore=Trinidad|Abb=La Paz|Real Oruro=Oruro""",
"EC": """LDU Quito=Quito|CS Emelec=Guayaquil|Independiente Valle=Sangolqui|Barcelona SC=Guayaquil|Deportivo Cuenca=Cuenca|Universidad Catolica=Quito|El Nacional=Quito|Macara=Ambato|Sd Aucas=Quito|Delfin=Manta|Mushuc Runa=Ambato|Cd River Plate Ecuador=Guayaquil|
Tecnico Universitario=Ambato|Manta=Manta|Cd Olmedo=Riobamba|Ldu Loja=Loja|Orense=Machala|Deportivo Quito=Quito|Fuerza Amarilla=Machala|Cumbaya=Quito|Libertad=Loja|Club 9 De Octubre=Guayaquil|Gualaceo=Gualaceo|Deportivo Quevedo=Quevedo|Ldu Portoviejo=Portoviejo|Imbabura Sporting Club=Ibarra|Vinotinto de Ecuador=Quito""",
"CO": """Deportes Tolima=Ibague|Millonarios=Bogota|Independiente Medellin=Medellin|Deportivo Cali=Cali|Deportivo Pasto=Pasto|Once Caldas=Manizales|Envigado FC=Envigado|America de Cali=Cali|Atletico Junior=Barranquilla|Atletico Nacional=Medellin|Independiente Santa Fe=Bogota|
Santa Fe=Bogota|Atletico Bucaramanga=Bucaramanga|Internacional de Bogota=Bogota|Aguilas Doradas=Rionegro|La Equidad=Bogota|Atletico Huila=Neiva|Deportivo Pereira=Pereira|Patriotas FC=Tunja|Patriotas=Tunja|Jaguares de Cordoba=Monteria|Boyaca Chico FC=Tunja|
Deportivo Boyaca Chico Futbol Club=Tunja|Alianza Petrolera=Barrancabermeja|Union Magdalena=Santa Marta|Cortulua=Tulua|Fortaleza CEIF=Bogota|Fortaleza FC=Bogota|Cucuta Deportivo=Cucuta|Llaneros FC=Villavicencio|Deportivo Rionegro=Rionegro|Real Cartagena=Cartagena|Deportes Quindio=Armenia|Corporacion Deportes Quindio=Armenia""",
"PE": """Sporting Cristal=Lima|Alianza Lima=Lima|Fbc Melgar=Arequipa|Universitario De Deportes=Lima|Sport Huancayo=Huancayo|Real Garcilaso=Cusco|Universidad Tecnica=Cajamarca|Ayacucho FC=Ayacucho|CD Universidad San Martin=Lima|Universidad Cesar Vallejo=Trujillo|
Club Deportivo Union Comercio=Moyobamba|Cienciano=Cusco|Deportivo Municipal=Lima|Sport Boys=Callao|Club Alianza Atletico=Sullana|Academia Cantolao=Callao|Juan Aurich=Chiclayo|Binacional=Juliaca|Carlos A Manucci=Trujillo|Club Atletico Grau=Piura|Leon De Huanuco=Huanuco|
ADT=Tarma|Alianza Universidad=Huanuco|Deportivo Garcilaso=Cusco|Jose Galvez=Chimbote|Sport Rosario=Huaraz|Carlos Stein=Chiclayo|Santa Rosa De Pucallpa=Pucallpa|Sport Loreto=Pucallpa|Los Caimanes=Chiclayo|Juan Pablo Ii College=Chongoyape""",
"MX": """Tigres UANL=Monterrey|Monterrey=Monterrey|Cruz Azul=Mexico City|Toluca=Toluca|Pachuca=Pachuca de Soto|Atlas=Guadalajara|Puebla=Puebla|Puebla FC=Puebla|Guadalajara=Guadalajara|Guadalajara Chivas=Guadalajara|Necaxa=Aguascalientes|America=Mexico City|Club America=Mexico City|
Leon=Leon de los Aldama|Club Leon=Leon de los Aldama|Pumas UNAM=Mexico City|UNAM Pumas=Mexico City|Santos=Torreon|Santos Laguna=Torreon|Tijuana=Tijuana|Club Tijuana=Tijuana|Queretaro=Santiago de Queretaro|Gallos Blancos=Santiago de Queretaro|Atletico de San Luis=San Luis Potosi|
Atl. San Luis=San Luis Potosi|San Luis=San Luis Potosi|FC Juarez=Ciudad Juarez|Veracruz=Veracruz|Monarcas=Morelia|Monarcas Morelia=Morelia|Club Atletico Morelia=Morelia|Mazatlan FC=Mazatlan|Chiapas=Tuxtla|Chiapas FC=Tuxtla|Atlante=Cancun|CF Atlante=Cancun|Lobos BUAP=Puebla|
Leones Negros=Guadalajara|Dorados de Sinaloa=Culiacan|Estudiantes Tecos=Guadalajara"""}
MLS = """Columbus Crew=Columbus OH|Portland Timbers=Portland OR|Vancouver Whitecaps=Vancouver CA|FC Dallas=Frisco TX|Philadelphia Union=Philadelphia PA|Sporting Kansas City=Kansas City KS|Real Salt Lake=Salt Lake City UT|Toronto FC=Toronto CA|New England Revolution=Boston MA|
San Jose Earthquakes=San Jose CA|Colorado Rapids=Denver CO|LAFC=Los Angeles CA|Los Angeles FC=Los Angeles CA|Seattle Sounders FC=Seattle WA|Seattle Sounders=Seattle WA|Orlando City SC=Orlando FL|Orlando City=Orlando FL|Atlanta United FC=Atlanta GA|Atlanta Utd=Atlanta GA|FC Cincinnati=Cincinnati OH|
LA Galaxy=Los Angeles CA|Los Angeles Galaxy=Los Angeles CA|New York City FC=The Bronx NY|New York City=The Bronx NY|Chicago Fire FC=Chicago IL|Chicago Fire=Chicago IL|CF Montreal=Montreal CA|Houston Dynamo FC=Houston TX|Houston Dynamo=Houston TX|D.C. United=Washington DC|DC United=Washington DC|
Red Bull New York=Newark NJ|New York Red Bulls=Newark NJ|Minnesota United FC=Minneapolis MN|Minnesota United=Minneapolis MN|Inter Miami CF=Fort Lauderdale FL|Nashville SC=Nashville TN|Austin FC=Austin TX|Charlotte FC=Charlotte NC|St. Louis CITY SC=St. Louis MO|Chivas USA=Los Angeles CA|San Diego FC=San Diego CA"""
ISO = {"CA", "MX", "PR", "JP", "GB"}
CA_CITY = {"toronto", "vancouver", "montreal"}


def pairs(text):
    return [tuple(x.strip().rsplit("=", 1)) for x in text.replace("\n", "").split("|") if x.strip()]


def main(path):
    idx, byid = {}, {}
    for r in csv.reader(open(path, encoding="utf8"), delimiter="\t", quoting=csv.QUOTE_NONE):
        rec = dict(lat=float(r[4]), lon=float(r[5]), cc=r[8], adm=r[10], pop=int(r[14] or 0), alt=float(r[16] or 0), tz=r[17], gid=r[0], name=r[1])
        byid[r[0]] = rec["alt"]
        for nm in {norm(r[1]), norm(r[2])} | {norm(x) for x in r[3].split(",") if x}:
            idx.setdefault((nm, r[8]), []).append(rec)
    out, missing, grid = [], [], {}
    for rec in {x["gid"]: x for v in idx.values() for x in v}.values():
        grid.setdefault((round(rec["lat"]), round(rec["lon"])), []).append(rec)

    def near(lat, lon):
        c = [x for i in (-1, 0, 1) for j in (-1, 0, 1) for x in grid.get((round(lat) + i, round(lon) + j), [])]
        return min(c, key=lambda x: (x["lat"] - lat) ** 2 + ((x["lon"] - lon) * math.cos(math.radians(lat))) ** 2)

    def add(sport, kind, key, city, cc, adm=None, a="", z=""):
        c = [x for x in idx.get((norm(city), cc), []) if adm is None or x["adm"] == adm]
        if not c:
            missing.append((sport, key, city, cc, adm)); return
        b = max(c, key=lambda x: x["pop"])
        out.append([sport, kind, key, a, z, b["name"], round(b["lat"], 4), round(b["lon"], 4), int(max(b["alt"], 0)), b["tz"], b["gid"]])

    def us(sport, kind, key, place, a="", z=""):
        city, st = place.rsplit(" ", 1)
        if st in ISO and (st != "CA" or norm(city) in CA_CITY):
            add(sport, kind, key, city, st, None, a, z)
        elif st == "NY" and city == "Queens":
            add(sport, kind, key, "Brooklyn", "US", "NY", a, z)
        else:
            add(sport, kind, key, city, "US", st, a, z)
    for k, v in pairs(US): us("Basketball", "team", k, v)
    for k, v in pairs(NBL): add("Basketball", "team", k, v[:-3], v[-2:])
    moved = {m[0] for m in NFL_MOVES}
    for k, v in pairs(NFL):
        if k not in moved: us("American Football", "team", k, v)
    for k, a, z, v in NFL_MOVES: us("American Football", "team", k, v, a, z)
    for k, v in pairs(MLB_PARKS): us("Baseball", "venue", k, v)
    for k, v in pairs(AFL_V): add("Australian Rules", "venue", k, v, "AU")
    for k, v in pairs(AFL_T): add("Australian Rules", "team", k, v, "AU")
    for k, v in pairs(RU_T): add("Rugby Union", "team", k, v[:-3], v[-2:])
    for k, v in pairs(CURRIE): add("Rugby Union", "team", k, v, "ZA")
    for r in csv.DictReader(open(HERE.parent / "ice_hockey/improve_data/arenas.csv", encoding="utf8")):
        if r["lat"] and r["tz"]:
            gid = str(r["geonames_id"]).split(".")[0]
            b = near(float(r["lat"]), float(r["lon"]))  # an arena without a GeoNames id takes the nearest town's elevation, never 0
            out.append(["Ice Hockey", "team", r["team"], r["valid_from"], r["valid_to"], r["city"] or b["name"], round(float(r["lat"]), 4), round(float(r["lon"]), 4),
                        int(max(byid.get(gid, b["alt"]), 0)), r["tz"], gid or b["gid"]])
    for r in csv.DictReader(open(HERE.parent / "rugby_league/improve_data/venues.csv", encoding="utf8")):
        b = near(float(r["lat"]), float(r["lon"]))
        out.append(["Rugby League", "venue", r["venue_id"], "", "", r["place"], r["lat"], r["lon"], int(max(b["alt"], 0)), r["tz"], b["gid"]])
    for cc, t in SOC.items():
        for k, v in pairs(t): add("Soccer", "team:" + cc, k, v, cc)
    for k, v in pairs(MLS): us("Soccer", "team:MLS", k, v)
    (HERE / "params").mkdir(exist_ok=True)
    with open(HERE / "params/places.csv", "w", newline="", encoding="utf8") as fh:
        w = csv.writer(fh, lineterminator="\n"); w.writerow("sport kind key from to city lat lon alt_m tz geonames_id".split()); w.writerows(out)
    print(len(out), "places;", "missing:", missing)


if __name__ == "__main__":
    main(sys.argv[1])
