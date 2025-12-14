# Stalker-Cam – käyttöohje (UI)

## 1. Yleiskuva
Stalker-Cam on työpöytäsovellus, jolla käynnistetään ja hallitaan kameravalvontaa ja konenäköpohjaista havaintojen laskentaa. Käyttö tapahtuu graafisen käyttöliittymän (UI) kautta.

UI koostuu kolmesta välilehdestä:
- **Basic**
- **Detection**
- **Storage / Logs**

Taustalla näkyvä hologrammi on visuaalinen elementti eikä vaikuta toimintaan.

---

## 2. Basic-välilehti (peruskäyttö)

### Kamera
- **Kamera**: Valitse käytettävä kamera pudotusvalikosta.
  - Sovellus tunnistaa automaattisesti kaikki `/dev/video*`-laitteet.
- **Päivitä listat**: Päivittää kameraluettelon.
  - Käytä tätä, jos liität/irrotat kameran kesken käytön.

### Resoluutio ja FPS
- **Resoluutio**: Valitse kameran tukema resoluutio (esim. 1280×720).
- **FPS**: Kuinka monta kuvaa sekunnissa käsitellään.
  - Pienempi arvo = vähemmän kuormitusta
  - Suurempi arvo = tarkempi seuranta

### Output dir
- **Output dir**: Hakemisto, johon havainnot ja tallenteet kirjoitetaan.
- **Valitse…**: Avaa hakemistovalitsimen.

### Ajominuutit
- **Ajominuutit (0 = ei rajoitusta)**
  - `0` → ajo jatkuu kunnes painat **STOP**
  - `>0` → ajo pysähtyy automaattisesti annetun ajan jälkeen

### Ohjauspainikkeet
- **START**: Käynnistää ajon valituilla asetuksilla.
- **STOP**: Pysäyttää käynnissä olevan prosessin hallitusti.
- **Pimennä näyttö nyt**: Sammuttaa näytön DPMS:llä (ajo jatkuu taustalla).

### Status
Näyttää nykytilan, esim.:
- `Stopped`
- `Running`
- `Stopped (exit=…)`

---

## 3. Detection-välilehti (havaintojen asetukset)

### Model
- **Model**: Käytettävä YOLO-malli (esim. `yolov8n.pt`).
  - Polku voi olla suhteellinen tai absoluuttinen.

### Conf
- **Conf** (confidence threshold):
  - Matalampi = enemmän havaintoja, enemmän virhehavaintoja
  - Korkeampi = vähemmän mutta varmemmat havainnot

### Infer every N frames
- Kuinka monen framien välein inferenssi ajetaan.
  - Esim. `2` = joka toinen frame

### Headless
- **Headless (ei preview-ikkunaa)**:
  - Päällä → ei OpenCV-previewta
  - Suositeltu jatkuvassa ajossa/etäajossa

### Preview secs
- **Preview secs (kohdistus)**:
  - Kuinka monta sekuntia preview-ikkuna näkyy ajon alussa
  - `0` = ei previewta

---

## 4. Storage / Logs -välilehti (tallennus ja lokit)

### Tallennusasetukset
- **save_every_sec**: Kuinka usein kuvia tallennetaan (sekunteina).
- **max_save_per_id**: Maksimimäärä tallennuksia yhtä kohdetta kohti.
- **ttl_sec**: Kuinka kauan kohdetta pidetään aktiivisena (sekunteina).
- **blank_after_sec**: Aika, jonka jälkeen näyttö pimennetään automaattisesti.
  - `0` = pois käytöstä

### Logs
Näyttää reaaliaikaisesti:
- käynnistyskomennot
- `camcount.py`-ulostulon
- virheet ja tilaviestit

### Avaa output-kansio
Avaa tallennushakemiston tiedostoselaimeen.

---

## 5. Tyypillinen käyttöprosessi
1. Valitse **Kamera**
2. Valitse **Resoluutio** ja **FPS**
3. Tarkista **Output dir**
4. Säädä tarvittaessa Detection-asetukset
5. Paina **START**
6. (Halutessa) pimennä näyttö
7. Seuraa tilaa ja lokia
8. Paina **STOP**, kun ajo on valmis

---

## 6. Huomioita
- Jos kamera ei näy listassa: paina **Päivitä listat**.
- Headless-tila on suositeltu, jos et tarvitse preview-ikkunaa.
- Hologrammi on vain visuaalinen watermark, ei toiminnallinen elementti.

