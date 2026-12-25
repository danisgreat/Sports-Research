"""Which college is meant? One rule for both basketball models (23 December 2026).

    find(name, teams) -> (name in the ratings or None, why)      teams: {name in the ratings: [.., .., .., .., last game day, games]}

A name is accepted only when every word of it belongs to the school it is matched to, and every word of the school's own name is in the request.
So 'USC Upstate' can never be the USC Trojans ('upstate' is not a word of theirs), and 'Loyola' alone is refused because three schools share it.
Nothing is guessed from a shared beginning or from half of the words. A nickname alone is accepted when one Division I school has it.
SCHOOLS lists the 364 Division I sides of 2026-27 and Saint Francis (PA), which left after 2025-26; to add a short name, add it to the last field of that school's line.
"""
from __future__ import annotations

import itertools
import re
import unicodedata
from functools import lru_cache

SCHOOLS = {  # name in the ratings: (school without the nickname, older names of the same school in the ratings, other names of the school)
    "Abilene Christian Wildcats": ("Abilene Christian", [], "ACU, Abilene Chr"),
    "Air Force Falcons": ("Air Force", [], "USAFA"),
    "Akron Zips": ("Akron", [], ""),
    "Alabama A&M Bulldogs": ("Alabama A&M", [], "AAMU"),
    "Alabama Crimson Tide": ("Alabama", [], "Bama"),
    "Alabama State Hornets": ("Alabama State", [], ""),
    "Alcorn State Braves": ("Alcorn State", [], "Alcorn"),
    "American University Eagles": ("American University", [], "American, American U"),
    "App State Mountaineers": ("App State", ["Appalachian State Mountaineers"], "Appalachian State, Appalachian"),
    "Arizona State Sun Devils": ("Arizona State", [], ""),
    "Arizona Wildcats": ("Arizona", [], ""),
    "Arkansas Razorbacks": ("Arkansas", [], ""),
    "Arkansas State Red Wolves": ("Arkansas State", [], "Ark State"),
    "Arkansas-Pine Bluff Golden Lions": ("Arkansas-Pine Bluff", [], "UAPB, Ark Pine Bluff, AR Pine Bluff, Pine Bluff"),
    "Army Black Knights": ("Army", [], "Army West Point"),
    "Auburn Tigers": ("Auburn", [], ""),
    "Austin Peay Governors": ("Austin Peay", [], ""),
    "BYU Cougars": ("BYU", [], "Brigham Young"),
    "Ball State Cardinals": ("Ball State", [], ""),
    "Baylor Bears": ("Baylor", [], ""),
    "Bellarmine Knights": ("Bellarmine", [], ""),
    "Belmont Bruins": ("Belmont", [], ""),
    "Bethune-Cookman Wildcats": ("Bethune-Cookman", [], "Bethune"),
    "Binghamton Bearcats": ("Binghamton", [], ""),
    "Boise State Broncos": ("Boise State", [], ""),
    "Boston College Eagles": ("Boston College", [], ""),
    "Boston University Terriers": ("Boston University", [], "Boston U, Boston Univ"),
    "Bowling Green Falcons": ("Bowling Green", [], "Bowling Green State, BGSU"),
    "Bradley Braves": ("Bradley", [], ""),
    "Brown Bears": ("Brown", [], ""),
    "Bryant Bulldogs": ("Bryant", [], ""),
    "Bucknell Bison": ("Bucknell", [], ""),
    "Buffalo Bulls": ("Buffalo", [], ""),
    "Butler Bulldogs": ("Butler", [], ""),
    "Cal Poly Mustangs": ("Cal Poly", [], "Cal Poly SLO, Cal Poly San Luis Obispo"),
    "Cal State Bakersfield Roadrunners": ("Cal State Bakersfield", [], "CSU Bakersfield, CS Bakersfield, Bakersfield, CSUB, Cal St Bakersfield"),
    "Cal State Fullerton Titans": ("Cal State Fullerton", [], "CSU Fullerton, CS Fullerton, Fullerton, CSUF, Cal St Fullerton"),
    "Cal State Northridge Matadors": ("Cal State Northridge", [], "CSU Northridge, CS Northridge, Northridge, CSUN, Cal St Northridge"),
    "California Baptist Lancers": ("California Baptist", [], "Cal Baptist, CBU, California Baptist University"),
    "California Golden Bears": ("California", [], "Cal, Cal Berkeley, UC Berkeley"),
    "Campbell Fighting Camels": ("Campbell", [], ""),
    "Canisius Golden Griffins": ("Canisius", [], "Canisius College"),
    "Central Arkansas Bears": ("Central Arkansas", [], "UCA, Cent Arkansas"),
    "Central Connecticut Blue Devils": ("Central Connecticut", [], "Central Connecticut State, CCSU, Central Conn, Central Conn State"),
    "Central Michigan Chippewas": ("Central Michigan", [], "CMU, Cent Michigan"),
    "Charleston Cougars": ("Charleston", [], "College of Charleston, Col of Charleston, Col Charleston, CofC, Charleston College"),
    "Charleston Southern Buccaneers": ("Charleston Southern", [], "Charleston So, CSU Buccaneers"),
    "Charlotte 49ers": ("Charlotte", [], "UNC Charlotte, UNCC"),
    "Chattanooga Mocs": ("Chattanooga", [], "UT Chattanooga, UTC, Tennessee Chattanooga"),
    "Chicago State Cougars": ("Chicago State", [], ""),
    "Cincinnati Bearcats": ("Cincinnati", [], "Cincy"),
    "Clemson Tigers": ("Clemson", [], ""),
    "Cleveland State Vikings": ("Cleveland State", [], ""),
    "Coastal Carolina Chanticleers": ("Coastal Carolina", [], "Coastal Car, CCU"),
    "Colgate Raiders": ("Colgate", [], ""),
    "Colorado Buffaloes": ("Colorado", [], ""),
    "Colorado State Rams": ("Colorado State", [], ""),
    "Columbia Lions": ("Columbia", [], ""),
    "Coppin State Eagles": ("Coppin State", [], ""),
    "Cornell Big Red": ("Cornell", [], ""),
    "Creighton Bluejays": ("Creighton", [], ""),
    "Dartmouth Big Green": ("Dartmouth", [], "Dartmouth College"),
    "Davidson Wildcats": ("Davidson", [], "Davidson College"),
    "Dayton Flyers": ("Dayton", [], ""),
    "DePaul Blue Demons": ("DePaul", [], "De Paul"),
    "Delaware Blue Hens": ("Delaware", [], ""),
    "Delaware State Hornets": ("Delaware State", [], ""),
    "Denver Pioneers": ("Denver", [], ""),
    "Detroit Mercy Titans": ("Detroit Mercy", [], "Detroit, UDM"),
    "Drake Bulldogs": ("Drake", [], ""),
    "Drexel Dragons": ("Drexel", [], ""),
    "Duke Blue Devils": ("Duke", [], ""),
    "Duquesne Dukes": ("Duquesne", [], ""),
    "East Carolina Pirates": ("East Carolina", [], "ECU"),
    "East Tennessee State Buccaneers": ("East Tennessee State", [], "ETSU, East Tenn State, E Tennessee State"),
    "East Texas A&M Lions": ("East Texas A&M", ["Texas A&M-Commerce Lions"], "Texas A&M Commerce, A&M Commerce, TAMU Commerce, ETAMU"),
    "Eastern Illinois Panthers": ("Eastern Illinois", [], "EIU"),
    "Eastern Kentucky Colonels": ("Eastern Kentucky", [], "EKU"),
    "Eastern Michigan Eagles": ("Eastern Michigan", [], "EMU"),
    "Eastern Washington Eagles": ("Eastern Washington", [], "EWU"),
    "Elon Phoenix": ("Elon", [], "Elon College"),
    "Evansville Purple Aces": ("Evansville", [], ""),
    "Fairfield Stags": ("Fairfield", [], ""),
    "Fairleigh Dickinson Knights": ("Fairleigh Dickinson", [], "FDU, F Dickinson, Farleigh Dickinson"),
    "Florida A&M Rattlers": ("Florida A&M", [], "FAMU"),
    "Florida Atlantic Owls": ("Florida Atlantic", [], "FAU, Fla Atlantic"),
    "Florida Gators": ("Florida", [], ""),
    "Florida Gulf Coast Eagles": ("Florida Gulf Coast", [], "FGCU, Fla Gulf Coast"),
    "Florida International Panthers": ("Florida International", [], "FIU, Florida Intl, Fla International"),
    "Florida State Seminoles": ("Florida State", [], "FSU, Fla State"),
    "Fordham Rams": ("Fordham", [], ""),
    "Fresno State Bulldogs": ("Fresno State", [], "Fresno"),
    "Furman Paladins": ("Furman", [], ""),
    "Gardner-Webb Runnin' Bulldogs": ("Gardner-Webb", [], ""),
    "George Mason Patriots": ("George Mason", [], "GMU"),
    "George Washington Revolutionaries": ("George Washington", ["George Washington Colonials"], "GW, GWU, Geo Washington"),
    "Georgetown Hoyas": ("Georgetown", [], ""),
    "Georgia Bulldogs": ("Georgia", [], ""),
    "Georgia Southern Eagles": ("Georgia Southern", [], "Ga Southern, GA Southern"),
    "Georgia State Panthers": ("Georgia State", [], "Ga State"),
    "Georgia Tech Yellow Jackets": ("Georgia Tech", [], "Ga Tech"),
    "Gonzaga Bulldogs": ("Gonzaga", [], ""),
    "Grambling Tigers": ("Grambling", [], "Grambling State"),
    "Grand Canyon Lopes": ("Grand Canyon", [], "GCU"),
    "Green Bay Phoenix": ("Green Bay", [], "Wisconsin Green Bay, UW Green Bay, UWGB, Wis Green Bay"),
    "Hampton Pirates": ("Hampton", [], ""),
    "Harvard Crimson": ("Harvard", [], ""),
    "Hawai'i Rainbow Warriors": ("Hawai'i", [], "Hawaii"),
    "High Point Panthers": ("High Point", [], ""),
    "Hofstra Pride": ("Hofstra", [], "Hofstra College"),
    "Holy Cross Crusaders": ("Holy Cross", [], "Holy Cross College"),
    "Houston Christian Huskies": ("Houston Christian", [], "Houston Baptist, HCU, HBU"),
    "Houston Cougars": ("Houston", [], ""),
    "Howard Bison": ("Howard", [], ""),
    "IU Indianapolis Jaguars": ("IU Indianapolis", ["IUPUI Jaguars"], "IUPUI, IU Indy, IUI, IU Indpls"),
    "Idaho State Bengals": ("Idaho State", [], ""),
    "Idaho Vandals": ("Idaho", [], ""),
    "Illinois Fighting Illini": ("Illinois", [], ""),
    "Illinois State Redbirds": ("Illinois State", [], "ISU Redbirds, Ill State"),
    "Incarnate Word Cardinals": ("Incarnate Word", [], "UIW"),
    "Indiana Hoosiers": ("Indiana", [], ""),
    "Indiana State Sycamores": ("Indiana State", [], ""),
    "Iona Gaels": ("Iona", [], "Iona College"),
    "Iowa Hawkeyes": ("Iowa", [], ""),
    "Iowa State Cyclones": ("Iowa State", [], ""),
    "Jackson State Tigers": ("Jackson State", [], ""),
    "Jacksonville Dolphins": ("Jacksonville", [], ""),
    "Jacksonville State Gamecocks": ("Jacksonville State", [], "Jax State, JSU Gamecocks"),
    "James Madison Dukes": ("James Madison", [], "JMU"),
    "Kansas City Roos": ("Kansas City", [], "UMKC, Missouri Kansas City, UM Kansas City"),
    "Kansas Jayhawks": ("Kansas", [], ""),
    "Kansas State Wildcats": ("Kansas State", [], "K State"),
    "Kennesaw State Owls": ("Kennesaw State", [], ""),
    "Kent State Golden Flashes": ("Kent State", [], "Kent"),
    "Kentucky Wildcats": ("Kentucky", [], ""),
    "LSU New Orleans Privateers": ("LSU New Orleans", ["New Orleans Privateers"], "New Orleans, LSUNO"),
    "LSU Tigers": ("LSU", [], "Louisiana State"),
    "La Salle Explorers": ("La Salle", [], "LaSalle"),
    "Lafayette Leopards": ("Lafayette", [], "Lafayette College"),
    "Lamar Cardinals": ("Lamar", [], ""),
    "Le Moyne Dolphins": ("Le Moyne", [], "LeMoyne, Le Moyne College"),
    "Lehigh Mountain Hawks": ("Lehigh", [], ""),
    "Liberty Flames": ("Liberty", [], ""),
    "Lindenwood Lions": ("Lindenwood", [], ""),
    "Lipscomb Bisons": ("Lipscomb", [], ""),
    "Little Rock Trojans": ("Little Rock", [], "Arkansas Little Rock, UALR, Ark Little Rock, AR Little Rock, UA Little Rock"),
    "Long Beach State Beach": ("Long Beach State", [], "Long Beach, LBSU, CSU Long Beach, Cal State Long Beach"),
    "Long Island University Sharks": ("Long Island University", [], "LIU, Long Island, LIU Brooklyn"),
    "Longwood Lancers": ("Longwood", [], ""),
    "Louisiana Ragin' Cajuns": ("Louisiana", [], "Louisiana Lafayette, UL Lafayette, LA Lafayette, ULL, UL Ragin Cajuns"),
    "Louisiana Tech Bulldogs": ("Louisiana Tech", [], "La Tech, LA Tech"),
    "Louisville Cardinals": ("Louisville", [], ""),
    "Loyola Chicago Ramblers": ("Loyola Chicago", [], "Loyola IL, Loyola Illinois, Loyola Chi"),
    "Loyola Maryland Greyhounds": ("Loyola Maryland", [], "Loyola MD, Loyola University Maryland"),
    "Loyola Marymount Lions": ("Loyola Marymount", [], "LMU, Loyola CA"),
    "Maine Black Bears": ("Maine", [], ""),
    "Manhattan Jaspers": ("Manhattan", [], "Manhattan College"),
    "Marist Red Foxes": ("Marist", [], "Marist College"),
    "Marquette Golden Eagles": ("Marquette", [], ""),
    "Marshall Thundering Herd": ("Marshall", [], ""),
    "Maryland Eastern Shore Hawks": ("Maryland Eastern Shore", ["Maryland-Eastern Shore Hawks"], "UMES, MD Eastern Shore, Md Eastern Shore"),
    "Maryland Terrapins": ("Maryland", [], ""),
    "Massachusetts Minutemen": ("Massachusetts", ["UMass Minutemen"], "UMass, U Mass, UMass Amherst"),
    "McNeese Cowboys": ("McNeese", [], "McNeese State"),
    "Memphis Tigers": ("Memphis", [], ""),
    "Mercer Bears": ("Mercer", [], ""),
    "Mercyhurst Lakers": ("Mercyhurst", [], ""),
    "Merrimack Warriors": ("Merrimack", [], "Merrimack College"),
    "Miami (OH) RedHawks": ("Miami (OH)", ["Miami (OH) Redhawks"], "Miami Ohio, Miami U Ohio, Miami U, Miami University, M OH, Miami University Ohio, Miami O"),
    "Miami Hurricanes": ("Miami", [], "Miami FL, Miami U FL, Miami Florida, Miami Fla, University of Miami"),
    "Michigan State Spartans": ("Michigan State", [], ""),
    "Michigan Wolverines": ("Michigan", [], ""),
    "Middle Tennessee Blue Raiders": ("Middle Tennessee", [], "Middle Tennessee State, MTSU, Middle Tenn, Middle Tenn State, Mid Tennessee, Mid Tennessee State"),
    "Milwaukee Panthers": ("Milwaukee", [], "Wisconsin Milwaukee, UW Milwaukee, UWM, Wis Milwaukee"),
    "Minnesota Golden Gophers": ("Minnesota", [], ""),
    "Mississippi State Bulldogs": ("Mississippi State", [], "Miss State"),
    "Mississippi Valley State Delta Devils": ("Mississippi Valley State", [], "MVSU, Miss Valley State, Mississippi Valley, Miss Valley, MS Valley State, MS Valley"),
    "Missouri State Bears": ("Missouri State", [], "Mo State, SW Missouri State"),
    "Missouri Tigers": ("Missouri", [], "Mizzou"),
    "Monmouth Hawks": ("Monmouth", [], "Monmouth NJ"),
    "Montana Grizzlies": ("Montana", [], ""),
    "Montana State Bobcats": ("Montana State", [], ""),
    "Morehead State Eagles": ("Morehead State", [], ""),
    "Morgan State Bears": ("Morgan State", [], ""),
    "Mount St. Mary's Mountaineers": ("Mount St. Mary's", [], "Mt St Marys, Mount Saint Marys, Mt Saint Marys, Mount St Marys MD"),
    "Murray State Racers": ("Murray State", [], ""),
    "NC State Wolfpack": ("NC State", [], "North Carolina State, N Carolina State, North Carolina St"),
    "NJIT Highlanders": ("NJIT", [], "New Jersey Tech, New Jersey Institute of Technology"),
    "Navy Midshipmen": ("Navy", [], ""),
    "Nebraska Cornhuskers": ("Nebraska", [], ""),
    "Nevada Wolf Pack": ("Nevada", [], ""),
    "New Hampshire Wildcats": ("New Hampshire", [], ""),
    "New Haven Chargers": ("New Haven", [], ""),
    "New Mexico Lobos": ("New Mexico", [], ""),
    "New Mexico State Aggies": ("New Mexico State", [], ""),
    "Niagara Purple Eagles": ("Niagara", [], ""),
    "Nicholls Colonels": ("Nicholls", [], "Nicholls State"),
    "Norfolk State Spartans": ("Norfolk State", [], ""),
    "North Alabama Lions": ("North Alabama", [], ""),
    "North Carolina A&T Aggies": ("North Carolina A&T", [], "NC A&T, NCAT, N Carolina A&T, North Carolina A&T State"),
    "North Carolina Central Eagles": ("North Carolina Central", [], "NC Central, NCCU, N Carolina Central, No Carolina Central"),
    "North Carolina Tar Heels": ("North Carolina", [], "UNC, UNC Chapel Hill, N Carolina"),
    "North Dakota Fighting Hawks": ("North Dakota", [], "UND, N Dakota"),
    "North Dakota State Bison": ("North Dakota State", [], "NDSU, N Dakota State"),
    "North Florida Ospreys": ("North Florida", [], "UNF, N Florida"),
    "North Texas Mean Green": ("North Texas", [], "UNT, N Texas"),
    "Northeastern Huskies": ("Northeastern", [], ""),
    "Northern Arizona Lumberjacks": ("Northern Arizona", [], "NAU"),
    "Northern Colorado Bears": ("Northern Colorado", [], "UNC Bears, No Colorado"),
    "Northern Illinois Huskies": ("Northern Illinois", [], "NIU"),
    "Northern Iowa Panthers": ("Northern Iowa", [], "UNI"),
    "Northern Kentucky Norse": ("Northern Kentucky", [], "NKU"),
    "Northwestern State Demons": ("Northwestern State", [], "NW State, Northwestern LA, Northwestern State Louisiana, NSU Demons"),
    "Northwestern Wildcats": ("Northwestern", [], ""),
    "Notre Dame Fighting Irish": ("Notre Dame", [], ""),
    "Oakland Golden Grizzlies": ("Oakland", [], ""),
    "Ohio Bobcats": ("Ohio", [], "Ohio Athens"),
    "Ohio State Buckeyes": ("Ohio State", [], ""),
    "Oklahoma Sooners": ("Oklahoma", [], "OU Sooners"),
    "Oklahoma State Cowboys": ("Oklahoma State", [], "Okla State, OK State"),
    "Old Dominion Monarchs": ("Old Dominion", [], "ODU"),
    "Ole Miss Rebels": ("Ole Miss", [], "Mississippi"),
    "Omaha Mavericks": ("Omaha", [], "Nebraska Omaha, UNO Mavericks, Neb Omaha, UN Omaha"),
    "Oral Roberts Golden Eagles": ("Oral Roberts", [], "ORU"),
    "Oregon Ducks": ("Oregon", [], ""),
    "Oregon State Beavers": ("Oregon State", [], ""),
    "Pacific Tigers": ("Pacific", [], "University of the Pacific, UOP"),
    "Penn State Nittany Lions": ("Penn State", [], "PSU Nittany Lions, Pennsylvania State"),
    "Pennsylvania Quakers": ("Pennsylvania", [], "Penn"),
    "Pepperdine Waves": ("Pepperdine", [], ""),
    "Pittsburgh Panthers": ("Pittsburgh", [], "Pitt"),
    "Portland Pilots": ("Portland", [], ""),
    "Portland State Vikings": ("Portland State", [], ""),
    "Prairie View A&M Panthers": ("Prairie View A&M", [], "Prairie View, PVAMU, Prairie View AM, PV A&M"),
    "Presbyterian Blue Hose": ("Presbyterian", [], "Presbyterian College"),
    "Princeton Tigers": ("Princeton", [], ""),
    "Providence Friars": ("Providence", [], "Providence College"),
    "Purdue Boilermakers": ("Purdue", [], ""),
    "Purdue Fort Wayne Mastodons": ("Purdue Fort Wayne", [], "IPFW, PFW, Fort Wayne, Purdue Ft Wayne, Ft Wayne"),
    "Queens University Royals": ("Queens University", [], "Queens, Queens NC, Queens Charlotte, Queens University of Charlotte, Queens University Charlotte"),
    "Quinnipiac Bobcats": ("Quinnipiac", [], ""),
    "Radford Highlanders": ("Radford", [], ""),
    "Rhode Island Rams": ("Rhode Island", [], "URI, RI"),
    "Rice Owls": ("Rice", [], ""),
    "Richmond Spiders": ("Richmond", [], ""),
    "Rider Broncs": ("Rider", [], ""),
    "Robert Morris Colonials": ("Robert Morris", [], "RMU"),
    "Rutgers Scarlet Knights": ("Rutgers", [], ""),
    "SE Louisiana Lions": ("SE Louisiana", [], "Southeastern Louisiana, Southeast Louisiana, SELA, Southeastern LA, SE LA"),
    "SIU Edwardsville Cougars": ("SIU Edwardsville", [], "SIUE, Southern Illinois Edwardsville, S Illinois Edwardsville"),
    "SMU Mustangs": ("SMU", [], "Southern Methodist"),
    "Sacramento State Hornets": ("Sacramento State", [], "Sac State, Cal State Sacramento, CSU Sacramento, CS Sacramento, Sacramento"),
    "Sacred Heart Pioneers": ("Sacred Heart", [], ""),
    "Saint Joseph's Hawks": ("Saint Joseph's", [], "St Josephs PA, Saint Josephs PA, St Josephs Philadelphia, St Joes, Saint Joes, St Joseph, Saint Joseph"),
    "Saint Louis Billikens": ("Saint Louis", [], "SLU, St Louis"),
    "Saint Mary's Gaels": ("Saint Mary's", [], "St Marys CA, Saint Marys CA, St Marys California, Saint Marys College, St Marys College, Saint Marys College of California"),
    "Saint Peter's Peacocks": ("Saint Peter's", [], "St Peters, Saint Peter's College"),
    "Sam Houston Bearkats": ("Sam Houston", [], "Sam Houston State, SHSU"),
    "Samford Bulldogs": ("Samford", [], ""),
    "San Diego State Aztecs": ("San Diego State", [], "SDSU Aztecs"),
    "San Diego Toreros": ("San Diego", [], "USD Toreros"),
    "San Francisco Dons": ("San Francisco", [], "USF Dons"),
    "San José State Spartans": ("San José State", [], "San Jose State, SJSU"),
    "Santa Clara Broncos": ("Santa Clara", [], ""),
    "Seattle U Redhawks": ("Seattle U", [], "Seattle, Seattle University"),
    "Seton Hall Pirates": ("Seton Hall", [], ""),
    "Siena Saints": ("Siena", [], "Siena College"),
    "South Alabama Jaguars": ("South Alabama", [], "USA Jaguars, S Alabama"),
    "South Carolina Gamecocks": ("South Carolina", [], "S Carolina, South Car"),
    "South Carolina State Bulldogs": ("South Carolina State", [], "SC State, S Carolina State"),
    "South Carolina Upstate Spartans": ("South Carolina Upstate", [], "USC Upstate, SC Upstate, S Carolina Upstate, USCU"),
    "South Dakota Coyotes": ("South Dakota", [], "S Dakota, USD Coyotes"),
    "South Dakota State Jackrabbits": ("South Dakota State", [], "SDSU Jackrabbits, S Dakota State"),
    "South Florida Bulls": ("South Florida", [], "USF Bulls, S Florida"),
    "Southeast Missouri State Redhawks": ("Southeast Missouri State", [], "SEMO, SE Missouri State, Southeast Missouri, SE Missouri"),
    "Southern Illinois Salukis": ("Southern Illinois", [], "SIU, Southern Illinois Carbondale, SIU Carbondale, S Illinois, So Illinois"),
    "Southern Indiana Screaming Eagles": ("Southern Indiana", [], "USI, So Indiana"),
    "Southern Jaguars": ("Southern", [], "Southern University, Southern U, Southern Univ, Southern BR, Southern Baton Rouge, Southern LA, Southern A&M"),
    "Southern Miss Golden Eagles": ("Southern Miss", [], "Southern Mississippi, USM, So Miss, So Mississippi"),
    "Southern Utah Thunderbirds": ("Southern Utah", [], "SUU, So Utah"),
    "St. Bonaventure Bonnies": ("St. Bonaventure", [], "Saint Bonaventure, St Bonnies, St Bona"),
    "St. John's Red Storm": ("St. John's", [], "Saint Johns, St Johns NY, Saint Johns NY, St Johns New York"),
    "St. Thomas Tommies": ("St. Thomas", ["St. Thomas-Minnesota Tommies", "St. Thomas - Minnesota Tommies"], "St Thomas MN, Saint Thomas, St Thomas Minnesota, Saint Thomas MN, Saint Thomas Minnesota, UST Tommies"),
    "Stanford Cardinal": ("Stanford", [], ""),
    "Stephen F. Austin Lumberjacks": ("Stephen F. Austin", [], "SFA, SF Austin, Stephen F Austin State, Stephen Austin, SF Austin State"),
    "Stetson Hatters": ("Stetson", [], ""),
    "Stonehill Skyhawks": ("Stonehill", [], "Stonehill College"),
    "Stony Brook Seawolves": ("Stony Brook", [], "SUNY Stony Brook"),
    "Syracuse Orange": ("Syracuse", [], ""),
    "TCU Horned Frogs": ("TCU", [], "Texas Christian"),
    "Tarleton State Texans": ("Tarleton State", ["Tarleton Texans"], "Tarleton"),
    "Temple Owls": ("Temple", [], ""),
    "Tennessee State Tigers": ("Tennessee State", [], "Tenn State"),
    "Tennessee Tech Golden Eagles": ("Tennessee Tech", [], "Tenn Tech, TTU Golden Eagles"),
    "Tennessee Volunteers": ("Tennessee", [], "Tenn, UT Volunteers, UT Vols"),
    "Texas A&M Aggies": ("Texas A&M", [], "TAMU, Texas AM"),
    "Texas A&M-Corpus Christi Islanders": ("Texas A&M-Corpus Christi", [], "Texas A&M CC, TAMU CC, TAMUCC, A&M Corpus Christi, Texas A&M Corpus, AMCC, Corpus Christi, TX A&M CC, Texas A&M CChristi"),
    "Texas Longhorns": ("Texas", [], "UT Longhorns, UT Austin, Texas Austin"),
    "Texas Southern Tigers": ("Texas Southern", [], "TSU Tigers, TX Southern"),
    "Texas State Bobcats": ("Texas State", [], "Texas State San Marcos, TX State"),
    "Texas Tech Red Raiders": ("Texas Tech", [], ""),
    "The Citadel Bulldogs": ("The Citadel", [], "Citadel, Citadel Military"),
    "Toledo Rockets": ("Toledo", [], ""),
    "Towson Tigers": ("Towson", [], ""),
    "Troy Trojans": ("Troy", [], "Troy State"),
    "Tulane Green Wave": ("Tulane", [], ""),
    "Tulsa Golden Hurricane": ("Tulsa", [], ""),
    "UAB Blazers": ("UAB", [], "Alabama Birmingham, Ala Birmingham"),
    "UAlbany Great Danes": ("UAlbany", ["Albany Great Danes"], "Albany, Albany NY, SUNY Albany, University at Albany"),
    "UC Davis Aggies": ("UC Davis", [], "Cal Davis, California Davis"),
    "UC Irvine Anteaters": ("UC Irvine", [], "UCI, Cal Irvine, California Irvine, Irvine"),
    "UC Riverside Highlanders": ("UC Riverside", [], "UCR, Cal Riverside, California Riverside"),
    "UC San Diego Tritons": ("UC San Diego", [], "UCSD, Cal San Diego, California San Diego"),
    "UC Santa Barbara Gauchos": ("UC Santa Barbara", [], "UCSB, Cal Santa Barbara, California Santa Barbara, Santa Barbara"),
    "UCF Knights": ("UCF", [], "Central Florida"),
    "UCLA Bruins": ("UCLA", [], "California Los Angeles"),
    "UConn Huskies": ("UConn", [], "Connecticut, U Conn, Conn"),
    "UIC Flames": ("UIC", [], "Illinois Chicago, Ill Chicago, IL Chicago, Illinois Chi"),
    "UL Monroe Warhawks": ("UL Monroe", [], "Louisiana Monroe, ULM, LA Monroe, La Monroe"),
    "UMBC Retrievers": ("UMBC", [], "Maryland Baltimore County, MD Baltimore County, Md Baltimore Co"),
    "UMass Lowell River Hawks": ("UMass Lowell", [], "Massachusetts Lowell, Mass Lowell, U Mass Lowell, UML"),
    "UNC Asheville Bulldogs": ("UNC Asheville", [], "UNCA, North Carolina Asheville, NC Asheville"),
    "UNC Greensboro Spartans": ("UNC Greensboro", [], "UNCG, North Carolina Greensboro, NC Greensboro"),
    "UNC Wilmington Seahawks": ("UNC Wilmington", [], "UNCW, North Carolina Wilmington, NC Wilmington, Wilmington NC"),
    "UNLV Rebels": ("UNLV", [], "Nevada Las Vegas"),
    "USC Trojans": ("USC", [], "Southern California, Southern Cal, So Cal Trojans"),
    "UT Arlington Mavericks": ("UT Arlington", [], "UTA, Texas Arlington, TX Arlington"),
    "UT Martin Skyhawks": ("UT Martin", [], "UTM, Tennessee Martin, Tenn Martin, TN Martin"),
    "UT Rio Grande Valley Vaqueros": ("UT Rio Grande Valley", [], "UTRGV, Texas Rio Grande Valley, UT Rio Grande, TX Rio Grande Valley, Texas Rio Grande, UTRGV Vaqueros"),
    "UTEP Miners": ("UTEP", [], "Texas El Paso, TX El Paso, UT El Paso"),
    "UTSA Roadrunners": ("UTSA", [], "Texas San Antonio, UT San Antonio, TX San Antonio"),
    "Utah State Aggies": ("Utah State", [], ""),
    "Utah Tech Trailblazers": ("Utah Tech", [], "Dixie State"),
    "Utah Utes": ("Utah", [], ""),
    "Utah Valley Wolverines": ("Utah Valley", [], "UVU, Utah Valley State"),
    "VCU Rams": ("VCU", [], "Virginia Commonwealth, Va Commonwealth"),
    "VMI Keydets": ("VMI", [], "Virginia Military, Virginia Military Institute"),
    "Valparaiso Beacons": ("Valparaiso", [], "Valpo"),
    "Vanderbilt Commodores": ("Vanderbilt", [], "Vandy"),
    "Vermont Catamounts": ("Vermont", [], ""),
    "Villanova Wildcats": ("Villanova", [], ""),
    "Virginia Cavaliers": ("Virginia", [], "UVA"),
    "Virginia Tech Hokies": ("Virginia Tech", [], "Va Tech, VA Tech, VPI"),
    "Wagner Seahawks": ("Wagner", [], "Wagner College"),
    "Wake Forest Demon Deacons": ("Wake Forest", [], ""),
    "Washington Huskies": ("Washington", [], "UW Huskies, U Dub"),
    "Washington State Cougars": ("Washington State", [], "Wash State, WSU Cougars"),
    "Weber State Wildcats": ("Weber State", [], ""),
    "West Georgia Wolves": ("West Georgia", [], "UWG, W Georgia"),
    "West Virginia Mountaineers": ("West Virginia", [], "WVU, W Virginia"),
    "Western Carolina Catamounts": ("Western Carolina", [], "WCU, W Carolina"),
    "Western Illinois Leathernecks": ("Western Illinois", [], "WIU, W Illinois"),
    "Western Kentucky Hilltoppers": ("Western Kentucky", [], "WKU, W Kentucky"),
    "Western Michigan Broncos": ("Western Michigan", [], "WMU, W Michigan"),
    "Wichita State Shockers": ("Wichita State", [], ""),
    "William & Mary Tribe": ("William & Mary", [], "W&M, William Mary, Wm Mary"),
    "Winthrop Eagles": ("Winthrop", [], ""),
    "Wisconsin Badgers": ("Wisconsin", [], ""),
    "Wofford Terriers": ("Wofford", [], "Wofford College"),
    "Wright State Raiders": ("Wright State", [], ""),
    "Wyoming Cowboys": ("Wyoming", [], ""),
    "Xavier Musketeers": ("Xavier", [], "Xavier OH, Xavier Ohio"),
    "Yale Bulldogs": ("Yale", [], ""),
    "Youngstown State Penguins": ("Youngstown State", [], "Youngstown, YSU"),
    "Saint Francis Red Wolves": ("Saint Francis", ["Saint Francis Red Flash", "St. Francis (PA) Red Flash"], "Saint Francis PA, St Francis PA, Saint Francis Pennsylvania, St Francis U"),
}
COLLEGE_NAMES = {short.strip(): team for team, (_, _, names) in SCHOOLS.items() for short in names.split(",") if short.strip()}
UNCLEAR = {  # names that more than one school uses: refused, with the schools
    "loyola": ("Loyola Chicago", "Loyola Maryland", "Loyola Marymount"), "loyola university": ("Loyola Chicago", "Loyola Maryland", "Loyola Marymount"), "boston": ("Boston College", "Boston University"),
    "saint francis": ("St. Francis (PA)", "St. Francis Brooklyn", "St. Francis (IL)"), "ut": ("Texas", "Tennessee", "Utah"), "usd": ("San Diego", "South Dakota"), "usf": ("South Florida", "San Francisco"),
    "sdsu": ("San Diego State", "South Dakota State"), "uno": ("Omaha", "New Orleans"), "msu": ("Michigan State", "Mississippi State", "Montana State"), "osu": ("Ohio State", "Oklahoma State", "Oregon State"),
    "isu": ("Iowa State", "Illinois State", "Idaho State", "Indiana State"), "asu": ("Arizona State", "Arkansas State", "Alabama State"), "ksu": ("Kansas State", "Kennesaw State", "Kent State"), "csu": ("Colorado State", "Cleveland State", "Charleston Southern"),
    "washington university": ("Washington", "Washington University in St. Louis"), "pacific university": ("Pacific", "Pacific University in Oregon"), "xavier la": ("Xavier of Louisiana",), "xavier louisiana": ("Xavier of Louisiana",),
    "wsu": ("Washington State", "Wichita State", "Wright State", "Weber State"), "nsu": ("Norfolk State", "Northwestern State"), "tsu": ("Texas Southern", "Tennessee State"), "jsu": ("Jackson State", "Jacksonville State"), "cal state": ("Cal State Bakersfield", "Cal State Fullerton", "Cal State Northridge"),
    "ul": ("Louisiana", "UL Monroe"), "usa": ("South Alabama", "the national team"), "asheville": ("UNC Asheville", "Asheville")}
_DROP = {"university", "univ", "u", "the", "of", "at", "in", "and", "mens", "men", "basketball", "ncaa", "ncaab", "team"}
_SHORT = {"n": ("north", "northern"), "s": ("south", "southern"), "e": ("east", "eastern"), "w": ("west", "western"), "c": ("central",), "so": ("southern", "south"), "no": ("northern", "north"),
          "st": ("state", "saint"), "mt": ("mount",), "ft": ("fort",), "intl": ("international",), "cent": ("central",), "univ": ("university",)}


def words(name, saint=False):
    """Lower-case words without accents. 'A&M' is one word; 'St.' in front of a name is 'saint', behind it 'state' (names on file only: a request tries both)."""
    s = "".join(c for c in unicodedata.normalize("NFKD", str(name).replace("\u0131", "i")) if not unicodedata.combining(c)).lower()
    s = re.sub(r"['\u2019\u02bb`.]", "", s)
    s = re.sub(r"\b([a-z]) ?(?:&|\band\b) ?([mt])\b", r"\1and\2", s)
    w = [x for x in re.sub(r"[^\w]+|_", " ", s).split()]
    if saint:
        w = [("saint" if i == 0 or w[i - 1] in ("mount", "mt") else "state") if x == "st" else x for i, x in enumerate(w)]
    return w


def _variants(name):
    """The request's words, with 'St', 'N.' and the like written out in each possible way; a rank in front ('#5 Duke') is dropped."""
    s = re.sub(r"^\s*(?:#\s?\d{1,2}|\(\d{1,2}\)|no\.? ?\d{1,2})\s+", "", str(name), flags=re.I)
    w = words(s)
    if not w or len(w) > 9:
        return []
    many = [(x,) + (_SHORT.get(x, ()) if len(x) > 1 or i + 1 < len(w) else ()) for i, x in enumerate(w)]      # a last single letter is no direction: 'Georgia W'
    many = [m if sum(len(k) > 1 for k in many[:i]) < 4 else m[:1] for i, m in enumerate(many)]
    return list(dict.fromkeys(itertools.product(*many)))


@lru_cache(maxsize=1)
def _forms():
    """[(team, words of one form of the school's name, words of the nickname)], and nicknames that one school has."""
    out, nick = [], {}
    for team, (school, _, names) in SCHOOLS.items():
        n = frozenset(words(team[len(school):]))
        nick.setdefault(n, []).append(team)
        for f in [school, *names.split(",")]:
            w = words(f, True)
            for v in {tuple(w), tuple(x for x in w if x not in ("the", "of", "at"))}:
                if v:
                    out.append((team, v, n))
    return out, {k: v[0] for k, v in nick.items() if len(v) == 1}


@lru_cache(maxsize=4096)
def school(name):
    """(Division I school or None, schools that fit). More than one school: the name does not say which."""
    forms, nick = _forms()
    if " ".join(words(name, True)) in UNCLEAR:
        return None, UNCLEAR[" ".join(words(name, True))]
    tries = _variants(name)
    short = [tuple(x for x in q if x not in _DROP) for q in tries]
    # the words as they stand first; only then without 'university', 'men' and the like
    for qs, same in ((tries, lambda q, f, n: q[:len(f)] == f and set(q[len(f):]) <= n), (tries, _covered), (short, lambda q, f, n: q[:len(f)] == f and set(q[len(f):]) <= n), (short, _covered)):
        hit = {team for q in qs if q for team, f, n in forms if same(q, f, n)}
        if hit:
            return (min(hit) if len(hit) == 1 else None), tuple(sorted(hit))
    hit = {nick[frozenset(q)] for q in short if frozenset(q) in nick}
    return (min(hit) if len(hit) == 1 else None), tuple(sorted(hit))


def _covered(q, f, n):
    """Every word of the request is the school's or its nickname's, and the school's own words are all there (or the two are the same letters: 'NCState')."""
    return set(f) <= set(q) <= set(f) | n or "".join(q) == "".join(f)


def _small(name, teams):
    """A side outside Division I: the full name on file, or its beginning when no other side on file begins like that and only a nickname is left out."""
    fit, whole = set(), set()
    for q in _variants(name):
        for c in teams:
            w = _saved(c)
            if q and w[:len(q)] == q:
                (whole if len(w) == len(q) else fit).add(c)
    fit = whole or fit
    n = min((len(q) for q in _variants(name)), default=0)
    rest = {c: tuple(x for x in _saved(c)[n:] if x not in ("college", "university", "univ")) for c in fit}       # what the request leaves out
    if len(fit) > 1 and not any(r[:1] and r[0] in _STATES for r in rest.values()) and not set(words(name)) <= _MORE | {"saint", "new", "mount", "st"}:
        short = {c for c in fit if len(rest[c]) == 1 and not set(rest[c]) & _MORE}                                # 'Franklin' is the Franklin Grizzlies, not the Franklin Pierce Ravens
        fit = short or fit
    if len({rest[c] for c in fit}) == 1:                                                                          # one college written in two ways: the entry that played last
        fit = {max(fit, key=lambda c: teams[c][4])}
    return {c for c in fit if whole or len(fit) > 1 or (c not in _known() and len(rest[c]) <= 2 and not set(rest[c]) & _MORE)}


@lru_cache(maxsize=8192)
def _saved(team):
    return tuple(words(team, True))


_STATES = set("al ak az ar ca co ct de fl ga hi id il in ia ks ky la me md ma mi mn ms mo mt ne nv nh nj nm ny nc nd oh ok or pa ri sc sd tn tx ut vt va wa wv wi wy".split())
_MORE = _STATES | set("state college university christian baptist tech southern northern eastern western north south east west central valley city international lutheran methodist bible aandm aandt "
                      "hamilton middletown brooklyn boston hilo pacific marcos".split())


@lru_cache(maxsize=1)
def _known():
    return {t: team for team, (_, old, _) in SCHOOLS.items() for t in (team, *old)}


def find(name, teams):
    if not str(name or "").strip():
        return None, "no name"
    if name in teams and name not in _known():
        return name, "exact"
    team, fits = school(str(name))
    if team is None and name in _known():
        team = _known()[name]
    if team is not None:
        have = [t for t in (team, *SCHOOLS[team][1]) if t in teams]          # a renamed school has several entries: the one that played last
        if not have:
            return None, f"'{name}' is {team}, which has no rated game"
        t = max(have, key=lambda x: teams[x][4])
        return t, "exact" if t == name else f"'{name}' read as {t}"
    if len(fits) > 1:
        return None, f"'{name}' could be {' or '.join(fits[:4])}"
    fit = _small(name, teams)
    if len(fit) == 1:
        t = fit.pop()
        return t, f"'{name}' read as {t}"
    return None, f"'{name}' fits several small schools" if fit else f"'{name}' is not a college on file, word for word"
