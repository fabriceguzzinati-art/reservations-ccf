
import streamlit as st
import requests
from datetime import time, datetime
from zoneinfo import ZoneInfo

st.set_page_config(
    page_title="Réservations CCF",
    page_icon="📅",
    layout="centered"
)

PARIS = ZoneInfo("Europe/Paris")


# Connexion à Grist
def grist_headers():
    return {
        "Authorization": f"Bearer {st.secrets['GRIST_API_KEY']}"
    }


def grist_url(table):
    serveur = st.secrets["GRIST_SERVER"].rstrip("/")
    document = st.secrets["GRIST_DOC_ID"]
    return f"{serveur}/api/docs/{document}/tables/{table}/records"


# Chargement des enseignants avec leurs identifiants Grist
@st.cache_data(ttl=300)
def charger_enseignants():
    reponse = requests.get(
        grist_url("Enseignants"),
        headers=grist_headers(),
        timeout=20
    )
    reponse.raise_for_status()

    enseignants = {}

    for ligne in reponse.json()["records"]:
        valeurs = ligne["fields"]
        nom = valeurs.get("Noms", "")
        prenom = valeurs.get("Prénoms", "")

        if nom or prenom:
            nom_complet = f"{prenom} {nom}".strip()
            enseignants[nom_complet] = ligne["id"]

    return dict(sorted(enseignants.items()))


# Chargement des réservations
@st.cache_data(ttl=30)
def charger_reservations():
    reponse = requests.get(
        grist_url("Reservations"),
        headers=grist_headers(),
        timeout=20
    )
    reponse.raise_for_status()

    return reponse.json()["records"]


# Conversion des dates Grist en dates françaises
def convertir_date_grist(valeur):
    if not valeur:
        return None

    return datetime.fromtimestamp(
        float(valeur),
        tz=PARIS
    )


# Recherche d'un conflit
def verifier_conflit(salle, debut, fin, enseignants):
    reservations = charger_reservations()

    noms_par_id = {
        identifiant: nom
        for nom, identifiant in enseignants.items()
    }

    for reservation in reservations:
        champs = reservation["fields"]

        salle_existante = champs.get("Salle")
        debut_existant = convertir_date_grist(
            champs.get("Debut")
        )
        fin_existant = convertir_date_grist(
            champs.get("Fin")
        )

        if not debut_existant or not fin_existant:
            continue

        if (
            salle_existante == salle
            and debut_existant < fin
            and fin_existant > debut
        ):
            reference = champs.get("Enseignant")

            if isinstance(reference, list):
                reference = reference[-1]

            nom_enseignant = noms_par_id.get(
                reference,
                "Enseignant non identifié"
            )

            return nom_enseignant, debut_existant, fin_existant

    return None


# Interface
st.title("📅 Réservations des CCF")
st.write("Réservez un créneau pour vos épreuves.")

try:
    enseignants = charger_enseignants()
    erreur_chargement = None
except Exception:
    enseignants = {}
    erreur_chargement = "Impossible de charger les enseignants depuis Grist."

if erreur_chargement:
    st.error(erreur_chargement)


# Liste des salles
salles = (
    [f"Salle {i:03d}" for i in range(2, 21)]
    + [f"Salle {i}" for i in range(101, 123) if i != 119]
    + [f"Salle {i}" for i in range(201, 205)]
)


with st.form("reservation_form"):

    st.subheader("Informations sur l'épreuve")

    enseignant = st.selectbox(
        "Enseignant",
        list(enseignants.keys()),
        index=None,
        placeholder="Choisissez votre nom",
        disabled=not enseignants
    )

    classe = st.text_input("Classe")
    epreuve = st.text_input("Épreuve")

    salle = st.selectbox(
        "Salle",
        salles,
        index=None,
        placeholder="Choisissez une salle"
    )

    st.subheader("Date et horaires")

    date = st.date_input("Date de réservation")

    col1, col2 = st.columns(2)

    with col1:
        debut = st.time_input(
            "Heure de début",
            value=time(8, 0)
        )

    with col2:
        fin = st.time_input(
            "Heure de fin",
            value=time(10, 0)
        )

    commentaire = st.text_area("Commentaire (facultatif)")

    submitted = st.form_submit_button(
        "Vérifier la disponibilité"
    )

    if submitted:

        if not enseignant or not classe or not epreuve or not salle:
            st.error("Merci de remplir tous les champs obligatoires.")

        elif fin <= debut:
            st.error("L'heure de fin doit être après l'heure de début.")

        else:
            debut_datetime = datetime.combine(
                date, debut
            ).replace(tzinfo=PARIS)

            fin_datetime = datetime.combine(
                date, fin
            ).replace(tzinfo=PARIS)

            try:
                conflit = verifier_conflit(
                    salle,
                    debut_datetime,
                    fin_datetime,
                    enseignants
                )

                if conflit:
                    nom, debut_reserve, fin_reserve = conflit

                    st.error(
                        f"⚠️ Cette salle est déjà réservée par {nom}."
                    )

                    st.warning(
                        f"Réservation existante : "
                        f"{debut_reserve.strftime('%d/%m/%Y à %H:%M')} "
                        f"jusqu'à {fin_reserve.strftime('%H:%M')}."
                    )

                else:
                    st.success(
                        "✅ Ce créneau est disponible !"
                    )
                    st.info(
                        "La réservation n'est pas encore enregistrée."
                    )

            except Exception:
                st.error(
                    "Impossible de vérifier les disponibilités dans Grist."
                )


# Test de connexion
st.divider()
st.subheader("Connexion à Grist")

if st.button("Tester la connexion à Grist"):
    try:
        serveur = st.secrets["GRIST_SERVER"].rstrip("/")
        document = st.secrets["GRIST_DOC_ID"]

        url = f"{serveur}/api/docs/{document}/tables"

        reponse = requests.get(
            url,
            headers=grist_headers(),
            timeout=20
        )
        reponse.raise_for_status()

        tables = reponse.json().get("tables", [])
        noms = [table["id"] for table in tables]

        st.success("Connexion à Grist réussie !")
        st.write("Tables détectées :", ", ".join(noms))

    except Exception:
        st.error("Erreur lors de la connexion à Grist.")


# Affichage temporaire des réservations
if st.button("Afficher les réservations existantes"):
    try:
        reservations = charger_reservations()

        st.write(
            f"Nombre de réservations : {len(reservations)}"
        )

        for reservation in reservations:
            champs = reservation["fields"]

            st.write({
                "Salle": champs.get("Salle"),
                "Debut": champs.get("Debut"),
                "Fin": champs.get("Fin")
            })

    except Exception:
        st.error("Impossible de lire les réservations dans Grist.")
