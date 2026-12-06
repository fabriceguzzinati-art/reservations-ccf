
import streamlit as st
from datetime import time

st.set_page_config(
    page_title="Réservations CCF",
    page_icon="📅",
    layout="centered"
)

st.title("📅 Réservations des CCF")
st.write("Réservez un créneau pour vos épreuves.")

with st.form("reservation_form"):

    st.subheader("Informations sur l'épreuve")

    enseignant = st.text_input("Nom de l'enseignant")
    classe = st.text_input("Classe")
    epreuve = st.text_input("Épreuve")
    salle = st.text_input("Salle")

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

    commentaire = st.text_area(
        "Commentaire (facultatif)"
    )

    submitted = st.form_submit_button(
        "Vérifier et réserver"
    )

    if submitted:
        if not enseignant or not classe or not epreuve or not salle:
            st.error("Merci de remplir tous les champs obligatoires.")
        elif fin <= debut:
            st.error("L'heure de fin doit être après l'heure de début.")
        else:
            st.success("Formulaire correctement rempli !")
            st.info("La connexion à Grist sera ajoutée à l'étape suivante.")
