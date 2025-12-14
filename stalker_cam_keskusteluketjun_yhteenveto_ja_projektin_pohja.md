# Stalker-Cam – keskusteluketjun yhteenveto ja projektin pohja

## 1) Projektin tavoite

Stalker-Cam on Linux-koneessa (ThinkPad X250 / Linux Mint Cinnamon) pyörivä kevyt “ikkunavalvonta”-työkalu, joka:
- lukee webkameran kuvan V4L2:n kautta (`/dev/video0`)
- tunnistaa ja laskee liikkuvia kohteita (aluksi: person, car, dog, cat)
- kirjoittaa laskurit CSV-lokiin
- tallentaa kohteista kuvat kansiorakenteeseen (uudet kohteet heti, sama kohde aikavälein)
- tarjoaa käynnistyksessä kohdistusikkunan (zoom/pan)
- sammuttaa näytön automaattisesti idle-ajan jälkeen heijastusten vähentämiseksi

Tämän ketjun lopputulos: Stalker-Cam toimii käytännössä hyvin ja toimii alustana kahdelle seuraavalle kehitysaskelmalle:
1) oman mallin koulutus (omien objektien ja luokkien tunnistus; esim. automerkit)
2) yksinkertainen käyttöliittymä (UI) asetuksille, ajon tilalle ja datan tarkastelulle

---

## 2) Lähtötilanne ja reunaehdot

- Käytössä vanha ThinkPad X250, Linux Mint Cinnamon.
- DevOps-työ tehdään pääkoneella (Windows 11), mutta tämä X250 toimii “kenttälaitteena” / testialustana.
- Tavoite on jättää X250 ikkunalle yöhön kuvaamaan kadulle ja keräämään havaintodata.

---

## 3) Kamera ja V4L2: mitä ratkaistiin

### 3.1 Oikea paketti
- Paketin nimi oli aluksi sekaisin: oikea on `v4l-utils` (Video4Linux utils), ei “v41-utils”.

### 3.2 Kameralaitteen tunnistus
- Kameralaitteet listattiin:
  - Integrated Camera → `/dev/video0` ja `/dev/video1`
- Formaattien listaus vahvisti että `/dev/video0` on varsinainen videovirta.

### 3.3 Oikeudet ja “opened: False”
- OpenCV ei avannut kameraa, koska käyttäjä ei ollut `video`-ryhmässä.
- Ratkaisu:
  - `sudo usermod -aG video $USER`
  - sessio uusiksi (`newgrp video` tai ulos/sisään)

### 3.4 “Device or resource busy”
- V4L2 stream testissä tuli `VIDIOC_REQBUFS ... busy`, kun jokin prosessi piti kameraa auki.
- Ratkaisu:
  - `sudo fuser -v /dev/video0` ja tarvittaessa `sudo fuser -k /dev/video0`

### 3.5 Stream testit ja suorituskyky
- Kamera toimii MJPG 640×480, fps vaihtelee käytännössä.
- Kevyt suositusasetus vanhalle koneelle: MJPG + 640×480 + maltillinen fps + harvennettu inference.

---

## 4) Stalker-Cam ohjelma: mitä toteutettiin

### 4.1 Perusrunko
- Python-skripti `camcount.py`:
  - avaa kameran `cv2.VideoCapture(..., cv2.CAP_V4L2)`
  - käyttää Ultralytics YOLOv8 -mallia (`yolov8n.pt`) detektointiin
  - ajaa inferenceä joka N:s frame (`--infer_every`) CPU-kuorman vähentämiseksi

### 4.2 Laskenta ja lokitus
- Kirjoittaa `counts.csv`:
  - `*_frame` = montako kohdetta oli havaittavissa sillä inferenssikierroksella
  - `*_new` = montako uutta track-id:tä syntyi kyseiselle luokalle

### 4.3 “Objektikuvat omiin kansioihin”
- Luotiin kansiorakenne:
  - `outdir/objects/<class>/id_000001/`
- Tallennetaan:
  - crop-kuva (bbox-alue)
  - full-frame (konteksti)
  - bbox-tekstitiedosto

### 4.4 Tallennuspolitiikka (tärkeä)
Tarve: ei tallenneta jokaisesta framesta samaa kohdetta, mutta tallennetaan kaikki eri ohikulkijat.

Toteutus:
- uusi track-id ⇒ tallennus heti (kuva jokaisesta eri ihmisestä/objektista)
- sama track-id ⇒ tallennus vasta `--save_every_sec` välein
- turvarajat:
  - `--max_save_per_id`
  - `--ttl_sec` (siivoa vanhoja id:itä muistista)

### 4.5 Siisti lopetus
- Lisättiin `KeyboardInterrupt`-käsittely, jotta Ctrl+C pysäyttää ilman rumaa tracebackia.

---

## 5) Käyttökokemus ja operointi

### 5.1 Komentoriviajo
- Ajo toimii venvissä: `source .venv/bin/activate`.
- Headless-ajot toivat vakaan yökäytön.
- `--minutes` mahdollistaa testiajot ja automaattisen lopetuksen.

### 5.2 Kohdistusikkuna (uusi ominaisuus)
- Lisättiin käynnistyksen alussa preview-ikkuna:
  - zoom (`+`/`-`)
  - pan (nuolet/WASD)
  - reset (`r`)
  - lopetus (`q`)
- Tämän tarkoitus: kohdistaa kamera tarkasti kadulle ennen headless-tarkkailua.

### 5.3 Näytön sammutus heijastusten vähentämiseksi
- Lisättiin idle-perusteinen näytön sammutus:
  - idle-aika mitataan `xprintidle`
  - näyttö sammutetaan `xset dpms force off`
  - herää inputista (näppis/touchpad)

---

## 6) Nykyinen tilanne: mitä meillä on valmiina

Valmis ja toimiva Stalker-Cam V1:
- Kameran käyttö ja oikeudet kunnossa
- YOLOv8-pohjainen tunnistus ja laskenta
- CSV-loki
- Objektikuvien tallennus kansioihin
- Tallennuspolitiikka estää frame-spämmin
- Kohdistusikkuna
- Näytön automaattinen sammutus

---

## 7) Seuraavat kehitysaskeleet (roadmap)

### 7.1 Mallin koulutus (Training)
Tavoite: tunnistaa omia luokkia (esim. automerkit) ja parantaa tarkkuutta.
- Datasetin keruu Stalker-Camilla (tallennetut cropit + full-frame)
- Annotaatiot YOLO-formaatissa
- `data.yaml`
- YOLOv8 train (CLI/Python)
- Uusien painojen käyttöönotto `--model`-parametrilla

### 7.2 User Interface (UI)
Tavoite: yksinkertainen käyttöliittymä, jolla voi:
- valita device, resoluutio, fps, infer_every, conf
- käynnistää/stopata ajon
- nähdä “live-status” (fps, framecount, viimeiset havainnot)
- selata/avata tallennettuja objektikuvia
- katsoa CSV-yhteenveto (päivä/viikko)

Suositus UI-vaihtoehdoiksi (valitaan myöhemmin):
- kevyt paikallinen web-UI (Flask/FastAPI + yksinkertainen HTML)
- tai desktop (Tkinter) jos halutaan täysin offline

### 7.3 Tapahtumapohjainen laskenta (suositus)
Nykyinen laskenta on “ruudussa näkyy”-painotteinen.
Parannus kadulle:
- määritellään laskentalinja (2 pistettä)
- lasketaan ohitukset (IN/OUT)
- tallennetaan kuva vain linjan ylityksessä

---

## 8) Projektin nimeäminen ja reposuunnitelma

Projektin nimi: **Stalker-Cam**

Ehdotettu repo-rakenne:
- `src/` (jos irrotetaan modulaariseksi)
- `camcount.py` (CLI-entrypoint)
- `docs/` (asennus- ja käyttöohje)
- `scripts/` (systemd, export, summarize)
- `ui/` (tuleva UI)

---

## 9) Päätelmät

Ketjussa saatiin käytännössä tuotantokelpoinen V1-prototyyppi:
- toimii vanhalla Linux-läppärillä
- tekee sen mitä pitää: tarkkailu, laskenta, tallennus, kohdistus ja näytön sammutus

Jatko: koulutus + UI + (mahdollisesti) ohitustapahtumiin perustuva laskenta.

