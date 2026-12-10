# -*- coding: utf-8 -*-
"""Surveille la taille de la base Qdrant et crie quand elle baisse.

Le 25 novembre 2026, la collection `djibouti_knowledge` a disparu puis a été
reconstruite depuis une copie d'avril : la base est tombée de 5 212 à 3 548
fiches. Personne ne l'a vu pendant cinq jours, parce que le nombre de fiches
n'était vérifié qu'à la main. Ce script est là pour que ça ne se reproduise pas.

Il compare le nombre de fiches en base à une référence enregistrée dans
`tools/surveillance_base.json`, et il sort en code 1 dès que la base a perdu des
fiches ou que la collection a disparu. C'est ce code de sortie qui doit déclencher
l'alerte : rien n'est envoyé d'ici.

    python tools/surveiller_base.py                 # vérifie
    python tools/surveiller_base.py --enregistrer    # fixe la référence après un lot
    python tools/surveiller_base.py --tolerance 50   # ignore une baisse de 50 fiches

Codes de sortie : 0 tout va bien · 1 alerte (baisse ou collection absente)
· 2 vérification impossible (réseau, clés).

Pour l'automatiser sous Windows, une tâche planifiée quotidienne :

    schtasks /create /tn "Amiin - surveiller la base" /sc daily /st 08:00 ^
      /tr "cmd /c cd /d D:\\projet\\Agent_Amiin && python tools\\surveiller_base.py >> _surveillance.log 2>&1"

La tâche consigne alors chaque passage dans `_surveillance.log`, et son résultat
en échec signale la baisse. Acheminer l'alerte vers un e-mail ou une
notification reste à faire : ce script ne fait que détecter.
"""

import argparse
import json
import os
import sys
from datetime import datetime

ICI = os.path.dirname(os.path.abspath(__file__))
RACINE = os.path.dirname(ICI)
REFERENCE = os.path.join(ICI, "surveillance_base.json")
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
import embeddings as _E  # noqa: E402
COLLECTION = _E.collection_active()   # Voyage 4 depuis le 10/12/2026

for flux in (sys.stdout, sys.stderr):
    if hasattr(flux, "reconfigure"):
        flux.reconfigure(encoding="utf-8", errors="replace")


def _cle(nom: str) -> str:
    """Lit une clé dans l'environnement puis dans .env, comme le fait l'API."""
    valeur = os.environ.get(nom, "")
    if valeur:
        return valeur
    chemin = os.path.join(RACINE, ".env")
    if os.path.exists(chemin):
        with open(chemin, encoding="utf-8") as f:
            for ligne in f:
                ligne = ligne.strip()
                if ligne.startswith(nom + "="):
                    return ligne.split("=", 1)[1].strip().strip('"').strip("'")
    return ""


def compter() -> int:
    """Nombre exact de fiches. Lève si la collection n'existe pas."""
    from qdrant_client import QdrantClient
    url, cle = _cle("QDRANT_URL"), _cle("QDRANT_API_KEY")
    if not url or not cle:
        raise SystemExit("QDRANT_URL ou QDRANT_API_KEY absente (.env).")
    client = QdrantClient(url=url, api_key=cle, timeout=60)
    return client.count(COLLECTION, exact=True).count


def envoyer_alerte(sujet: str, corps: str) -> str:
    """Envoie l'alerte par e-mail. Retourne une ligne d'état, ne lève jamais.

    Même ordre que `auth._send_email` — API HTTP Brevo si `BREVO_API_KEY` est
    définie, sinon SMTP — mais le code n'est pas réutilisé : `auth.py` avale les
    échecs d'envoi, ce qui est le bon choix pour un code de vérification et le
    mauvais pour une alerte. Ici un envoi raté doit se voir.

    Destinataires : `SURVEILLANCE_EMAIL`, sinon `ADMIN_EMAILS`. Plusieurs
    adresses séparées par des virgules sont acceptées, la forme
    « Nom <adresse> » aussi, et un commentaire en fin de ligne est ignoré.
    Sans adresse valable, aucun envoi : le code de sortie 1 reste le signal.
    """
    import smtplib
    from email.message import EmailMessage
    from email.utils import parseaddr

    brut = _cle("SURVEILLANCE_EMAIL") or _cle("ADMIN_EMAILS")
    # Tolérant sur l'écriture : un commentaire en fin de ligne, la forme
    # « Nom <adresse> », et plusieurs adresses séparées par des virgules.
    brut = brut.split("#", 1)[0]
    destinataires = [parseaddr(morceau)[1] for morceau in brut.split(",")]
    destinataires = [a for a in destinataires if "@" in a]
    destinataire = ", ".join(destinataires)
    expediteur = _cle("SMTP_FROM")
    if not destinataires:
        return ("aucun e-mail envoyé : définir SURVEILLANCE_EMAIL dans .env "
                "(ou ADMIN_EMAILS)")
    if not expediteur:
        return "aucun e-mail envoyé : SMTP_FROM absente de .env"

    try:
        cle_brevo = _cle("BREVO_API_KEY")
        if cle_brevo:
            import requests
            nom, adresse = parseaddr(expediteur)
            reponse = requests.post(
                "https://api.brevo.com/v3/smtp/email",
                headers={"api-key": cle_brevo, "accept": "application/json"},
                json={"sender": {"name": nom or "Amiin", "email": adresse},
                      "to": [{"email": a} for a in destinataires],
                      "subject": sujet, "textContent": corps},
                timeout=20,
            )
            reponse.raise_for_status()
            return "e-mail envoyé à %s (Brevo)" % destinataire

        hote = _cle("SMTP_HOST")
        if not hote:
            return "aucun e-mail envoyé : ni BREVO_API_KEY ni SMTP_HOST dans .env"
        message = EmailMessage()
        message["Subject"] = sujet
        message["From"] = expediteur
        message["To"] = destinataire
        message.set_content(corps)
        port = int(_cle("SMTP_PORT") or "587")
        utilisateur, mot_de_passe = _cle("SMTP_USER"), _cle("SMTP_PASSWORD")
        serveur = (smtplib.SMTP_SSL(hote, port, timeout=20) if port == 465
                   else smtplib.SMTP(hote, port, timeout=20))
        with serveur:
            if port != 465:
                serveur.starttls()
            if utilisateur:
                serveur.login(utilisateur, mot_de_passe or "")
            serveur.send_message(message)
        return "e-mail envoyé à %s (SMTP)" % destinataire
    except Exception as erreur:
        return "ENVOI D'E-MAIL ÉCHOUÉ (%s) — l'alerte n'est que dans ce journal" % erreur


def lire_reference() -> dict:
    if not os.path.exists(REFERENCE):
        return {}
    with open(REFERENCE, encoding="utf-8") as f:
        return json.load(f)


def ecrire_reference(fiches: int, note: str) -> dict:
    etat = lire_reference()
    historique = etat.get("historique", [])
    historique.append({
        "date": datetime.now().strftime("%Y-%m-%d %H:%M"),
        "fiches": fiches,
        "note": note,
    })
    etat = {
        "collection": COLLECTION,
        "fiches_attendues": fiches,
        "fixee_le": datetime.now().strftime("%Y-%m-%d %H:%M"),
        "note": note,
        "historique": historique[-60:],
    }
    with open(REFERENCE, "w", encoding="utf-8") as f:
        json.dump(etat, f, ensure_ascii=False, indent=2)
    return etat


def main(argv=None) -> int:
    parseur = argparse.ArgumentParser(description="Surveille la taille de la base Qdrant.")
    parseur.add_argument("--enregistrer", action="store_true",
                         help="fixer la référence sur le nombre actuel (après un lot légitime)")
    parseur.add_argument("--note", default="",
                         help="pourquoi la référence change, ex. « lot transport »")
    parseur.add_argument("--tolerance", type=int, default=0,
                         help="baisse acceptée sans alerte, en nombre de fiches (défaut 0)")
    parseur.add_argument("--sans-email", action="store_true",
                         help="n'envoyer aucun e-mail, se contenter du code de sortie")
    parseur.add_argument("--essai-email", action="store_true",
                         help="envoyer un e-mail d'essai et sortir, pour vérifier l'acheminement")
    args = parseur.parse_args(argv)

    horodatage = datetime.now().strftime("%Y-%m-%d %H:%M")

    if args.essai_email:
        print("[%s] %s" % (horodatage, envoyer_alerte(
            "Amiin — essai de l'alerte de surveillance",
            "Ceci est un essai. Si vous lisez ce message, l'alerte de "
            "tools/surveiller_base.py vous atteindra.\n")))
        return 0

    try:
        fiches = compter()
    except SystemExit:
        raise
    except Exception as erreur:
        texte = ("La collection « %s » est injoignable ou absente : %s\n\n"
                 "C'est exactement le signal de l'incident du 25/11/2026, quand la "
                 "collection avait disparu.\n"
                 "Verifier le cluster Qdrant, puis restaurer :\n"
                 "  python tools/qdrant_backup.py restore "
                 "_backups_qdrant/<la plus recente>\n" % (COLLECTION, erreur))
        print("[%s] ALERTE — collection injoignable ou absente : %s"
              % (horodatage, erreur))
        for ligne in texte.splitlines()[2:]:
            if ligne:
                print("           " + ligne)
        if not args.sans_email:
            print("           " + envoyer_alerte(
                "Amiin — ALERTE : base de connaissances injoignable", texte))
        return 1

    if args.enregistrer:
        etat = ecrire_reference(fiches, args.note or "référence fixée à la main")
        print("[%s] Référence fixée : %d fiches (%s)" % (horodatage, fiches, etat["note"]))
        return 0

    etat = lire_reference()
    attendues = etat.get("fiches_attendues")
    if attendues is None:
        ecrire_reference(fiches, "première référence")
        print("[%s] Première référence enregistrée : %d fiches." % (horodatage, fiches))
        return 0

    ecart = fiches - attendues
    if ecart < -abs(args.tolerance):
        texte = ("La base de connaissances Amiin a perdu %d fiches.\n\n"
                 "  attendues : %d (reference fixee le %s, %s)\n"
                 "  en base    : %d\n\n"
                 "Si la baisse est voulue, fixer la nouvelle reference :\n"
                 "  python tools/surveiller_base.py --enregistrer --note \"...\"\n\n"
                 "Sinon, restaurer la sauvegarde la plus recente :\n"
                 "  python tools/qdrant_backup.py restore "
                 "_backups_qdrant/<la plus recente>\n"
                 % (-ecart, attendues, etat.get("fixee_le", "?"),
                    etat.get("note", ""), fiches))
        print("[%s] ALERTE — la base a perdu %d fiches : %d attendues, %d en base."
              % (horodatage, -ecart, attendues, fiches))
        print("           Référence fixée le %s (%s)."
              % (etat.get("fixee_le", "?"), etat.get("note", "")))
        print("           Si la baisse est voulue : --enregistrer --note \"...\".")
        print("           Sinon : tools/qdrant_backup.py restore, sauvegarde la plus récente.")
        if not args.sans_email:
            print("           " + envoyer_alerte(
                "Amiin — ALERTE : %d fiches perdues dans la base" % -ecart, texte))
        return 1

    if ecart > 0:
        print("[%s] %d fiches (+%d depuis la référence du %s). Rien d'anormal ;"
              " fixer la nouvelle référence avec --enregistrer."
              % (horodatage, fiches, ecart, etat.get("fixee_le", "?")))
        return 0

    print("[%s] %d fiches, conforme à la référence." % (horodatage, fiches))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
