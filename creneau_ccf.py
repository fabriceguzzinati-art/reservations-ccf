import streamlit as st
import requests
from datetime import time, datetime, timedelta
from zoneinfo import ZoneInfo

st.set_page_config(
    page_title="Réservations CCF",
    page_icon="📅",
    layout="centered"
)


st.markdown("""
<style>
    .stApp {
        background-color: #F5F7FA;
    }

    h1, h2, h3 {
        color: #164B70 !important;
    }

    .stButton > button,
    .stFormSubmitButton > button {
        background-color: #164B70;
        color: white;
        border-radius: 8px;
        border: none;
        font-weight: 600;
    }

    .stButton > button:hover,
    .stFormSubmitButton > button:hover {
        background-color: #E96B19;
        color: white;
        border: none;
    }

    [data-testid="stVerticalBlockBorderWrapper"] {
        background-color: white;
        border-radius: 10px;
        border-color: #DCE3EA;
    }

    hr {
        border-color: #DCE3EA;
    }
</style>
""", unsafe_allow_html=True)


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


# Chargement des enseignants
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
