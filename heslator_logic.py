from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
import os
import json
import sys
import string
import math
from PySide6.QtCore import QThread, Signal
from datetime import datetime
import random

sys.stdout.reconfigure(encoding="utf-8")  # pro změnu šifrování znaků v terminálu


dir_path = os.path.dirname(os.path.abspath(__file__))
work_dir = os.path.join(dir_path, "work_files")
large_slovnik = os.path.join(work_dir, "Pwdb_top-10000000.txt")
generator_slovnik_cz = os.path.join(work_dir, "slovnik_generator_cz.txt")
generator_slovnik_en = os.path.join(work_dir, "slovnik_generator_en.txt")

guest_path = os.path.join(dir_path, "users", "guest.dat")


# ZÍSKÁNÍ KLÍČE
def derive_key(password: str, salt: bytes) -> bytes:
    password  # .encode() zjistit proč encode - encode se dává pokud chcem dát string na nějkou věc - utf-8 ascii atd. proč? idk
    kdf = PBKDF2HMAC(
        algorithm=hashes.SHA256(),
        length=32,
        salt=salt,
        iterations=1_200_000,  # Generuju hash klíč. Tento hash klíč pak používáme jako klíč pro symetrické šifrování díky AES(Advanced encryption standard)
    )

    key = kdf.derive(password.encode())
    # print(f"{key.hex()} je klic")
    return key


# Š I F R O V Á N Í
def encrypt(data: bytes, password=None, key=None, salt=None):  # šifrování
    # print("Sifruji")

    if key == None:
        salt = os.urandom(16)  # generuju salt, 16 bitů
        key = derive_key(
            password, salt
        )  # generuju klíč přes volání funkce, zadávám heslo a salt(může být veřejný)
    else:
        key = key
        salt = salt
    nonce = os.urandom(
        12
    )  # generuji nonce - číslo co je jen jednou použito při šifrování

    aes = AESGCM(key)

    crypted_text = aes.encrypt(nonce, data, None)
    # print(f"Crypted text: {crypted_text}")
    # print(
    #     f"vracím:{salt+nonce+crypted_text} kde salt je: {salt} nonce je {nonce} a crypted text je {crypted_text}"
    # )
    return salt + nonce + crypted_text  # vracím salt nonce a šifrovaný text


# D E Š I F R O V Á N Í
def decrypt(encrypted_data: bytes, password=None, key=None) -> bytes:  # dešifrování
    # print("desifruji")
    salt = encrypted_data[0:16]
    # print(f"SALT: {salt}")
    nonce = encrypted_data[16:28]
    # print(f"NONCE: {nonce}")
    data = encrypted_data[28:]
    # print(f"DATAAA: {data}")
    if key == None:
        key = derive_key(password, salt)
    else:
        key = key

    aes = AESGCM(key)

    return aes.decrypt(nonce, data, None), key, salt


# načtení dat
def load_data(user_dir_path, heslo=None, key=None, salt=None):
    if not os.path.exists(user_dir_path):
        return None, False
    if os.path.getsize(user_dir_path) == 0:
        return new_data(heslo, user_dir_path)
    try:
        with open(user_dir_path, "rb") as f:
            data_bytes = f.read()

            # print(f"náhodná mrdka v user1.dat: {data_bytes}")
            desifrovana_bytes, key, salt = decrypt(data_bytes, heslo, key)
            json_string = desifrovana_bytes.decode("utf-8")
            data = json.loads(json_string)
            return data, True, key, salt
    except Exception as e:
        # print(f"nelze: {e}")
        return None, False, None, None


# Uložení dat
def save_data(user_dir_path: str, data: dict, key: None, salt: None, heslo: None):
    try:
        json_bytes = json.dumps(data, ensure_ascii=False).encode("utf-8")
        if heslo == None:
            zasifrovano = encrypt(data=json_bytes, key=key, salt=salt)
        else:
            zasifrovano = encrypt(data=json_bytes, password=heslo)
        with open(user_dir_path, "wb") as f:
            f.write(zasifrovano)
            return True
    except Exception as e:
        # print(f"Chyba při uložení: {e}")
        return False


# Pokud již uživatel má svůj soubor ale je prázdný.
def new_data(heslo, user_dir_path):

    # print("nová data")
    data = {
        "historie_rozbor": [],  # zde bude dict kde bude heslo score čas a čas rozboru
        "ulozena_hesla": [],  # zde bude platforma jméno heslo poznámka a score
        "nastaveni": {
            "Dark_mode": True,
        },
    }
    save_data(heslo=heslo, user_dir_path=user_dir_path, data=data, key="", salt="")
    return data, True


class Login:
    def __init__(self, jmeno, heslo):
        self.jmeno = jmeno
        self.heslo = heslo

        self.data = None
        self.prihlasen = False
        self.poznamka = ""
        self.prihlaseni()

    def prihlaseni(self):
        if self.jmeno and self.heslo:
            if (
                self.jmeno == "guest"
                and self.heslo == "guest"
                and not os.path.exists(guest_path)
            ):
                New_account("guest", "guest", "guest")
            user_dir_path = os.path.join(dir_path, "users", f"{self.jmeno}.dat")
            self.data, self.prihlasen, key, salt = load_data(
                heslo=self.heslo, user_dir_path=user_dir_path
            )
            self.Prihlaseno = Přihlášeno(key, user_dir_path, salt)
            # print(
            #     f"v logic key{self.Prihlaseno.key}"
            # )  # Lze dát .hex()díky žemu se to zobrazí líp
            if self.prihlasen:

                self.poznamka = "úspěšně přihlášen"
            else:
                self.poznamka = "Špatné heslo nebo poškozený soubor"

        else:
            self.prihlasen = False
            self.poznamka = "problém s přihlášením"

        return (self.poznamka, self.prihlasen)


class Přihlášeno:
    def __init__(self, key, user_dir_path, salt):
        self.key = key
        self.user_dir_path = user_dir_path
        self.salt = salt
        # vyjebaná funkce na ukládání klíče, ještě upravit co příjímá load a save a jsem šťastný


class New_account:
    def __init__(self, jmeno, heslo, heslo_2):
        self.jmeno = jmeno
        self.heslo = heslo
        self.heslo_2 = heslo_2
        self.zalozeni = False
        self.poznamka = ""
        self.prihlaseno = object
        self.create_new_account()

    def create_new_account(self):

        if self.heslo == self.heslo_2:
            new_user_dir_path = os.path.join(dir_path, "users", f"{self.jmeno}.dat")
            if os.path.exists(new_user_dir_path):
                self.zalozeni = False
                self.poznamka = "Tento uživatel již existuje"
            else:
                self.data, self.zalozeni = new_data(self.heslo, new_user_dir_path)
                if self.zalozeni:
                    self.poznamka = "učet byl úspěšně založen"
                    lg = Login(self.jmeno, self.heslo)
                    self.prihlaseno = lg.Prihlaseno
                else:
                    self.poznamka = "nepodařilo se založit účet"
            return self.poznamka, self.zalozeni
        else:
            self.poznamka = "hesla nesedí"
            self.zalozeni = False
            return self.poznamka, self.zalozeni


class Rozbor:
    def __init__(self, heslo, prihlaseno, ulozit):
        print(f"Přijímám rozbor - {heslo}")

        self.tipy_za_s = 25_000

        self.prihlaseno = (
            prihlaseno  # funkce díky které máme key atd pro volání loadu a savu
        )
        self.ulozit = ulozit

        self.heslo = heslo.strip()
        self.mala = 0
        self.velka = 0
        self.cislo = 0
        self.spec = 0
        self.delka = len(self.heslo)
        self.pot_zn = 0
        # self.mala2 = " "
        # self.velka2 = " "
        # self.cislo2 = " "
        # self.spec2 = " "
        # self.delka2 = " "

        self.minuly_znak = ""
        self.minuly_znak_presne = ""
        self.pocet_minuly_presne = 0
        self.pocet_minuly = 0
        self.heslo_error = ""
        self.heslo2 = "Heslo: " + self.heslo
        self.poznamka = ""

        self.raw_bits = 0.0
        self.final_bits = 0.0
        self.barva_sily = ""
        # rozbor hesla - znaky
        self.znaky = {}

        # slovnikový rozbor
        self.penalized_bits = 0.0
        self.penalized_coeficient = 1.0
        self.nalezena_slova = []
        self.pocet_nalezenych = 0
        self.slova = False

    def kontrola(self):
        # běh funkce kontrola
        self.reset_promennych(self.heslo)
        self.rozbor_pismen()
        self.potencialni_znaky()
        self.obsah_slovnikoveho_slova()
        self.entropie_znaku()
        self.penalizace()
        self.vyhodnoceni()
        self.odhadovany_cas, self.odhadovany_class = self.potencialni_cas(
            self.final_bits
        )
        self.maximalni_cas, self.maximalni_class = self.potencialni_cas(self.raw_bits)
        if self.ulozit:
            data, uspech, klic, salt = load_data(
                user_dir_path=self.prihlaseno.user_dir_path,
                key=self.prihlaseno.key,
                salt=self.prihlaseno.salt,
            )
            # print(f"Loadím data v rozboru: {data}")
            cas = datetime.now().strftime("%d.%m.%Y %H:%M:%S")
            data["historie_rozbor"].append(
                {"heslo": self.heslo, "final_bits": self.final_bits, "cas": cas}
            )
            # print(f"Nová data: {data}")
            # print("posílám data na save")
            save_data(
                user_dir_path=self.prihlaseno.user_dir_path,
                data=data,
                key=self.prihlaseno.key,
                salt=self.prihlaseno.salt,
                heslo=None,
            )
            # print("po savu")
            return {
                "final_bits": self.final_bits,
                "barva_sily": self.barva_sily,
                "nalezena_slova": self.nalezena_slova,
                "pocet_nalezenych": self.pocet_nalezenych,
                "mala": self.mala,
                "velka": self.velka,
                "spec": self.spec,
                "cisla": self.cislo,
                "delka": self.delka,
                "cas": self.odhadovany_cas,
                "cas_class": self.odhadovany_class,
            }
        elif not self.ulozit:
            print("Neukládám posílám finalbits")
            print(self.final_bits)
            return self.final_bits

    def reset_promennych(self, heslo):
        # kvůli workerovi volám dvakrát classu a tím pádem se výsledky zdovjnásobí,
        # proto je na začátku vždy resetnu

        self.heslo = heslo.strip()

        self.delka = len(self.heslo)

        self.heslo_error = ""
        self.heslo2 = "Heslo: " + self.heslo
        self.poznamka = ""

        # síla hesla

        self.raw_bits = 0.0
        self.final_bits = 0.0
        self.barva_sily = ""

        # rozbor hesla - znaky
        self.pot_zn = 0
        self.znaky = {}
        self.mala = 0
        self.velka = 0
        self.cislo = 0
        self.spec = 0

        self.minuly_znak = ""
        self.minuly_znak_presne = ""
        self.pocet_minuly_presne = 0
        self.pocet_minuly = 0

        # slovnikový rozbor

        self.penalized_bits = 0.0
        self.penalized_coeficient = 1.0
        self.nalezena_slova = []
        self.pocet_nalezenych = 0
        self.slova = False

    def potencialni_znaky(self):
        if self.mala > 0:
            self.pot_zn += len(string.ascii_lowercase)
        if self.velka > 0:
            self.pot_zn += len(string.ascii_uppercase)
        if self.cislo > 0:
            self.pot_zn += len(string.digits)
        if self.spec > 0:
            self.pot_zn += len(string.punctuation)
        # print(f"Potencialnich znaku je {self.pot_zn}")
        self.raw_bits = self.delka * math.log2(self.pot_zn)
        # print(f"Entropie hesla je: {self.raw_bits}")

    def obsah_slovnikoveho_slova(self):
        self.nalezena_slova = []
        self.penalized_bits = 0
        self.pocet_nalezenych = 0
        with open(large_slovnik, "r", encoding="utf-8") as f:
            slovnik = f.read().splitlines()

        velikost_slovniku = len(slovnik)
        minimal_lenght = 3
        nalezeno = False

        heslo_lower = self.heslo.lower()
        self.slovnikova_penalizace = 0
        while True:
            nalezeno = False
            for slovo in slovnik:
                slovo_lower = slovo.lower()
                # print(slovo)
                if len(slovo) <= minimal_lenght:
                    continue
                elif slovo_lower in heslo_lower:
                    idx = slovnik.index(slovo) + 1
                    entropie_slova = (
                        math.log2(velikost_slovniku / idx) if idx > 1 else 1
                    )
                    self.nalezena_slova.append(
                        {"slovo": slovo, "index": idx, "entropie": entropie_slova}
                    )
                    heslo_lower = heslo_lower.replace(slovo_lower, "", 1)
                    nalezeno = True
                    self.penalized_bits += entropie_slova
                    self.pocet_nalezenych += 1
                    break
                    # print(f"Slovo: {slovo}  a heslo {heslo_lower}")  # smazat
                    # print(f"index slova: {idx}")  # smazat
                    # print(f"Entropie: {entropie_slova}")  # smazat
                    # print(f"penalizace slovníke  m je: {self.penalized_bits}")  # smazat

            if not nalezeno:
                break

    def entropie_znaku(self):
        celkova_entropie_znaku = 0
        maximalni_entropie_znaku = -math.log2(1 / self.delka)

        print(f"max je asi {maximalni_entropie_znaku}")
        for i in self.znaky:
            p = self.znaky[i] / self.delka
            # print(f"Pecko je {p}")
            soucin = p * math.log2(p)
            # print(f"soucin je {soucin}")
            soucin = -soucin
            celkova_entropie_znaku += soucin
            # print(f"Celkova entropie znaku {celkova_entropie_znaku}")

        # vypocet procenta
        # print(f"Celkova entropie znaku {celkova_entropie_znaku}")
        procento = celkova_entropie_znaku / maximalni_entropie_znaku
        self.penalized_coeficient = procento
        procento = procento * 100
        # print(f"procento je {procento}%")

    def potencialni_cas(self, bity):
        self.cas = 2**bity / self.tipy_za_s
        self.sekundy = round(self.cas, 5)
        self.minuty = round(self.cas / 60, 2)
        self.hodiny = round(self.minuty / 60, 2)
        self.dny = round(self.hodiny / 24, 2)
        self.tydny = round(self.dny / 7, 2)
        self.mesice = round(self.tydny / 4, 2)
        self.roky = round(self.mesice / 12, 2)

        # self.score += self.raw_bits
        self.cas_class = 0

        if self.roky > 1:
            if self.roky > 1000:
                if self.roky > 1000000:
                    if self.roky > 1000000000:
                        self.cas_t = f"Více jak miliarda let"
                        self.cas_class = 6

                    else:
                        miliony = round(self.roky / 1000000, 2)

                        self.cas_t = f"{miliony} Milionů let"
                        self.cas_class = 6
                else:
                    tisicileti = round(self.roky / 1000, 2)
                    self.cas_t = f"{tisicileti} Tisíc let"
                    self.cas_class = 6
            else:
                self.cas_t = f"{self.roky} Roků"
                self.cas_class = 5
        elif self.mesice > 1:
            self.cas_t = f"{self.mesice} Měsíců"
            self.cas_class = 4
        elif self.tydny > 1:
            self.cas_t = f"{self.tydny} Týdnů"
            self.cas_class = 3
        elif self.dny > 1:
            self.cas_t = f"{self.dny} Dnů"
            self.cas_class = 2
        elif self.hodiny > 1:
            self.cas_t = f"{self.hodiny} Hodin"
            self.cas_class = 2
        elif self.minuty > 1:
            self.cas_t = f"{self.minuty} Minut"
            self.cas_class = 1
        else:
            self.cas_t = f"{self.sekundy} Sekund"
            self.cas_class = 1
        self.cas2 = f"Odhadovaný čas je: {self.cas_t}"

        # print(f"čas: {self.cas2}")
        return self.cas2, self.cas_class

    def rozbor_pismen(self):
        for i in self.heslo:
            # print(self.znaky)
            if i in self.znaky:
                self.znaky[i] += 1
            else:
                self.znaky[i] = 1
            if self.minuly_znak_presne == i:
                self.pocet_minuly_presne += 1

            else:
                self.minuly_znak_presne = i
                self.pocet_minuly_presne = 0
            if i.islower():
                self.mala += 1
                if self.minuly_znak == "m":

                    self.pocet_minuly += 1
                else:

                    self.minuly_znak = "m"
                    self.pocet_minuly = 0
            if i.isupper():
                self.velka += 1
                if self.minuly_znak == "v":

                    self.pocet_minuly += 1
                else:

                    self.minuly_znak = "v"
                    self.pocet_minuly = 0
            if i.isdigit():
                self.cislo += 1
                if self.minuly_znak == "c":

                    self.pocet_minuly += 1
                else:

                    self.minuly_znak = "c"
                    self.pocet_minuly = 0

            if i in string.punctuation:
                self.spec += 1
                if self.minuly_znak == "s":

                    self.pocet_minuly += 1
                else:

                    self.minuly_znak = "s"
                    self.pocet_minuly = 0

    def penalizace(self):
        # print(f"penalizace slovníkem je: {self.penalized_bits}")
        self.final_bits = self.raw_bits * self.penalized_coeficient
        self.final_bits = self.final_bits - self.penalized_bits
        # print(f"Finální bity jsou: {self.final_bits}")

    def vyhodnoceni(self):
        if self.final_bits > 100:
            self.barva_sily = "blue"
        elif self.final_bits > 80:
            self.barva_sily = "green"
        elif self.final_bits > 60:
            self.barva_sily = "yellow"
        elif self.final_bits > 40:
            self.barva_sily = "orange"
        else:
            self.barva_sily = "red"


class Rozbor_uložení:
    def __init__(self, nove_ulozeni):
        self.nove_ulozeni = nove_ulozeni


class Generátor_Fráze:
    def __init__(self, pocet_slov, specialni_uprava):
        self.pocet_slov = pocet_slov
        self.specialni_uprava = specialni_uprava
        self.jazyk = "cz"
        self.fraze = ""

        self.generovat()

    def generovat(self):
        if self.jazyk == "cz":
            with open(generator_slovnik_cz, "r", encoding="utf-8") as f:
                slovnik = f.read().splitlines()
        else:
            with open(generator_slovnik_en, "r", encoding="utf-8") as f:
                slovnik = f.read().splitlines()
        print(f"Loadnul jsem slovník {slovnik}")
        velikost_slovniku = len(slovnik)
        print(f"velikost slovníku je: {velikost_slovniku}")
        for _ in range(self.pocet_slov):
            cislo_slova = random.randint(0, velikost_slovniku - 1)
            print(f"Generuji číslo: {cislo_slova}")
            print(slovnik[cislo_slova])
            self.fraze = self.fraze + slovnik[cislo_slova]
            print(self.fraze)
        kontrola_fraze = Rozbor(heslo=self.fraze, ulozit=False, prihlaseno=None)
        vysledek = kontrola_fraze.kontrola()
        print(f"Fráze {self.fraze} má {vysledek} bitů")
        return self.fraze, vysledek


class Generátor_Hesla:
    def __init__(
        self,
        pocet_znaku,
        mala,
        velka,
        cisla,
        specialni_znaky,
        slovnikova_slova,
        vlastni_slovnikove,
    ):
        print("init generátoru hesla")
        self.pocet_znaku = pocet_znaku
        self.mala = mala
        self.velka = velka
        self.cisla = cisla
        self.specialni_znaky = specialni_znaky
        self.slovnikova_slova = slovnikova_slova
        self.vlastni_slovo = vlastni_slovnikove
        self.heslo = ""
        self.obsah_mala = False
        self.obsah_velka = False
        self.obsah_cisla = False
        self.obsah_specialni_znaky = False
        self.obsah_slovnikoveho_slova = False
        self.obsah_vlastni = False

        self.generovat()

    def reset(self):
        self.heslo = ""
        self.obsah_mala = False
        self.obsah_velka = False
        self.obsah_cisla = False
        self.obsah_specialni_znaky = False
        self.obsah_slovnikoveho_slova = False
        self.obsah_vlastni = False

    def generovat(self):
        heslo = ""
        moznosti = []
        if self.mala:
            moznosti.append("mala")
        if self.velka:
            moznosti.append("velka")
        if self.cisla:
            moznosti.append("cisla")
        if self.specialni_znaky:
            moznosti.append("specialni")
        if self.slovnikova_slova:
            moznosti.append("slovnikova")
        if self.vlastni_slovo != "":
            moznosti.append("vlastni")

        moznosti_delka = len(moznosti)
        for _ in range(self.pocet_znaku):
            znak = moznosti[random.randint(0, moznosti_delka - 1)]
            if znak == "mala":
                m = list(string.ascii_lowercase)
                d = len(string.ascii_lowercase)
                heslo = heslo + m[random.randint(0, d - 1)]
                self.obsah_mala = True
            if znak == "velka":
                v = list(string.ascii_uppercase)
                d = len(string.ascii_uppercase)
                heslo = heslo + v[random.randint(0, d - 1)]
                self.obsah_velka = True
            if znak == "cisla":
                c = list(string.digits)
                d = len(string.digits)
                heslo = heslo + c[random.randint(0, d - 1)]
                self.obsah_cisla = True
            if znak == "specialni":
                s = list(string.punctuation)
                d = len(string.punctuation)
                heslo = heslo + s[random.randint(0, d - 1)]
                self.obsah_specialni_znaky = True
            if znak == "slovnikova":
                self.jazyk = "cz"
                if self.jazyk == "cz":
                    with open(generator_slovnik_cz, "r", encoding="utf-8") as f:
                        slovnik = f.read().splitlines()
                else:
                    with open(generator_slovnik_en, "r", encoding="utf-8") as f:
                        slovnik = f.read().splitlines()
                # print(f"Loadnul jsem slovník {slovnik}")
                velikost_slovniku = len(slovnik)
                print(f"velikost slovníku je: {velikost_slovniku}")

                cislo_slova = random.randint(0, velikost_slovniku - 1)

                print(slovnik[cislo_slova])
                heslo = heslo + slovnik[cislo_slova]
                self.obsah_slovnikoveho_slova = True

            if znak == "vlastni":
                heslo = heslo + self.vlastni_slovo
                self.obsah_vlastni = True
        print(f"Máme po forcyklu kde heslo je: {heslo}")
        self.heslo = heslo
        for i in moznosti:
            for n in [
                ["mala", self.obsah_mala],
                ["velka", self.obsah_velka],
                ["cisla", self.obsah_cisla],
                ["specialni", self.obsah_specialni_znaky],
                ["slovnikova", self.obsah_slovnikoveho_slova],
                ["vlastni", self.obsah_vlastni],
            ]:
                if i == n[0]:
                    if n[1] == False:
                        print("Neobsahuje vše - generuji znova")
                        self.reset()
                        self.generovat()

            # if i == "mala":
            #     if self.obsah_mala == False:
            #         self.reset_generovano()
            #         self.generovat()
            # if i == "velka":
            #     if self.obsah_velka == False:
            #         self.reset_generovano()
            #         self.generovat()

            # if i == "cisla":
            #     if self.obsah_cisla == False:
            #         self.reset_generovano()
            #         self.generovat()


class Ulozeni:
    def __init__(self, jmeno, heslo, platforma, poznámka, přihlášeno, reset, cas):
        self.jmeno = jmeno
        self.heslo = heslo
        self.platforma = platforma
        self.poznamka = poznámka
        self.reset = reset
        self.cas = cas
        self.prihlaseno = (
            přihlášeno  # funkce díky které máme key atd pro volání loadu a savu
        )

        if self.reset:
            self.reset_penezenky()

        if not self.cas:
            print(f"MĚNÍM ČASSSSSS protože čas je {self.cas}")

            print(f"Teď je čassss: {self.cas}")

        self.nacteni()
        self.pridani()

    def nacteni(self):
        print("loaduju")

        self.data, self.uspech, self.klic, self.salt = load_data(
            user_dir_path=self.prihlaseno.user_dir_path,
            key=self.prihlaseno.key,
            salt=self.prihlaseno.salt,
        )

    def pridani(self):
        print(f"SELF TECKA CAS JE::::::::{self.cas}")
        if self.cas:
            print("upravuji")
            id = -1
            for i in self.data["ulozena_hesla"]:
                id += 1
                print(i["cas"])
                print(self.cas)
                if i["cas"] == self.cas:

                    print(f"Upravuji dict s id {id}")
                    self.data["ulozena_hesla"][id].update(
                        {
                            "jmeno": self.jmeno,
                            "heslo": self.heslo,
                            "platforma": self.platforma,
                            "poznamka": self.poznamka,
                            "cas": self.cas,
                        }
                    )
                else:
                    print("nesedi")
        else:
            print("přidávám data:")
            self.cas = datetime.now().strftime("%d.%m.%Y %H:%M:%S")
            self.data["ulozena_hesla"].append(
                {
                    "jmeno": self.jmeno,
                    "heslo": self.heslo,
                    "platforma": self.platforma,
                    "poznamka": self.poznamka,
                    "cas": self.cas,
                }
            )
        # print(self.data)
        save_data(
            user_dir_path=self.prihlaseno.user_dir_path,
            data=self.data,
            key=self.prihlaseno.key,
            salt=self.prihlaseno.salt,
            heslo=None,
        )
        print("uloženo")

    def reset_penezenky(self):
        self.nacteni()
        self.data["ulozena_hesla"] = []
        save_data(
            user_dir_path=self.prihlaseno.user_dir_path,
            data=self.data,
            key=self.prihlaseno.key,
            salt=self.prihlaseno.salt,
            heslo=None,
        )


class Nastaveni:
    def __init__(self):
        pass


class Worker_Rozbor(QThread):
    finished = Signal(dict)

    def __init__(self, metoda, heslo, Přihlášeno):

        super().__init__()
        self.metoda = metoda  # nepoužívá se - může se smazat
        self.heslo = heslo
        self.prihlaseno = Přihlášeno
        print("Init workera")

    def run(self):
        try:
            print("posílám do rozboru")

            rozebrano = Rozbor(self.heslo, self.prihlaseno, True)
            if len(self.heslo) > 0:
                vysledek = rozebrano.kontrola()
            else:
                print("heslo je prázdné!")
                pass

            print("mame vysledek v workeru")
            # Rozbor_uložení(vysledek)
            self.finished.emit(vysledek)
        except Exception as e:
            print(f"problem {e}")


class Worker_Generator(QThread):
    finished = Signal(str)

    def __init__(
        self,
        metoda,
        pocet_slov=None,
        specialni_fraze=None,
        pocet_znaku=None,
        mala=None,
        velka=None,
        cisla=None,
        specialni_znaky=None,
        slovnikova_slova=None,
        vlastni_slovnikove="",
    ):
        super().__init__()
        self.metoda = metoda  # zda generujem frázi nebo heslo

        # slovníková fráze
        self.pocet_slov = pocet_slov
        self.specialni_fraze = specialni_fraze

        # heslo
        self.pocet_znaku = pocet_znaku
        self.mala = mala
        self.velka = velka
        self.cisla = cisla
        self.specialni_znaky = specialni_znaky
        self.slovnikova_slova = slovnikova_slova
        self.vlastni_slovo = vlastni_slovnikove

    def run(self):
        try:
            print("posílám do generátoru")

            if self.metoda == "fraze":
                generovana_fraze = Generátor_Fráze(
                    self.pocet_slov, self.specialni_fraze
                )
                # generovana_fraze.kontrola()
                print("výsledek ve workeru generátoru")
                print(generovana_fraze.fraze)
                self.finished.emit(generovana_fraze.fraze)
            elif self.metoda == "heslo":
                print("Bude to heslo")
                generovane_heslo = Generátor_Hesla(
                    self.pocet_znaku,
                    self.mala,
                    self.velka,
                    self.cisla,
                    self.specialni_znaky,
                    self.slovnikova_slova,
                    self.vlastni_slovo,
                )
                self.finished.emit(generovane_heslo.heslo)

        except Exception as e:
            print(f"problem {e}")
