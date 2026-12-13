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
        headers=grist_headers(),
        timeout=20
    )
    reponse.raise_for_status()
    return reponse.json()["records"]


# Conversion des dates Grist
def convertir_date_grist(valeur):
    if not valeur:
        return None

    return datetime.fromtimestamp(
        float(valeur),
        tz=PARIS
    )


# Recherche d'un conflit
def verifier_conflit(salle, debut, fin, enseignants):

    # On vide le cache pour lire les dernières réservations
    charger_reservations.clear()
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


# Enregistrement dans Grist
def enregistrer_reservation(
    enseignant_id,
    classe,
    epreuve,
    salle,
    debut,
    fin,
    commentaire
):

    donnees = {
        "records": [
            {
                "fields": {
                    "Enseignant": enseignant_id,
                    "Classe": classe,
                    "Epreuve": epreuve,
                    "Salle": salle,
                    "Debut": debut.timestamp(),
                    "Fin": fin.timestamp(),
                    "Commentaire": commentaire
                }
            }
        ]
    }

    reponse = requests.post(
        grist_url("Reservations"),
        headers=grist_headers(),
        json=donnees,
        timeout=20
    )

    reponse.raise_for_status()
    return reponse.json()


# Enregistrement d'une absence dans Grist
def enregistrer_absence(
    date_ccf,
    enseignant_id,
    classe,
    nom_eleve,
    prenom_eleve,
    epreuve,
    motif,
    commentaire
):
    # Une colonne Grist de type Date attend un timestamp Unix en secondes.
    date_timestamp = datetime(
        date_ccf.year, date_ccf.month, date_ccf.day,
        tzinfo=ZoneInfo("UTC")
    ).timestamp()

    donnees = {
        "records": [
            {
                "fields": {
                    "Date_CCF": date_timestamp,
                    "Enseignant": enseignant_id,
                    "Classe": classe,
                    "Nom_Eleve": nom_eleve,
                    "Prenom_Eleve": prenom_eleve,
                    "Epreuve": epreuve,
                    "Motif": motif,
                    "Commentaire": commentaire
                }
            }
        ]
    }

    reponse = requests.post(
        grist_url("Eleves_Abs"),
        headers=grist_headers(),
        json=donnees,
        timeout=20
    )
    reponse.raise_for_status()
    return reponse.json()


# En-tête de l'application
col_logo, col_titre = st.columns([1, 3])

with col_logo:
    st.image("logo_lino.jpg", width=140)

with col_titre:
    st.title("Réservations des CCF")
    st.caption("Lycée Lino Ventura · Gestion des épreuves CCF")

st.divider()
tab_reservation, tab_jour, tab_semaine, tab_absence = st.tabs([
    "📝 Réserver",
    "📅 Planning quotidien",
    "🗓️ Planning hebdomadaire",
    "🚩 Signaler une absence"
])
try:
    enseignants = charger_enseignants()
    erreur_chargement = None
except Exception:
    enseignants = {}
    erreur_chargement = (
        "Impossible de charger les enseignants depuis Grist."
    )

if erreur_chargement:
    st.error(erreur_chargement)


# Liste des salles
salles = (
    [f"Salle {i:03d}" for i in range(2, 21)]
    + [f"Salle {i}" for i in range(101, 123) if i != 119]
    + [f"Salle {i}" for i in range(201, 205)]
)


with tab_reservation:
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

        commentaire = st.text_area(
            "Commentaire (facultatif)"
        )

        submitted = st.form_submit_button(
            "Enregistrer la réservation",
            type="primary"
        )

        if submitted:

            if (
                not enseignant
                or not classe.strip()
                or not epreuve.strip()
                or not salle
            ):
                st.error(
                    "Merci de remplir tous les champs obligatoires."
                )

            elif fin <= debut:
                st.error(
                    "L'heure de fin doit être après l'heure de début."
                )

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
                        resultat = enregistrer_reservation(
                            enseignants[enseignant],
                            classe.strip(),
                            epreuve.strip(),
                            salle,
                            debut_datetime,
                            fin_datetime,
                            commentaire.strip()
                        )

                        charger_reservations.clear()

                        st.success(
                            "✅ Réservation enregistrée dans Grist !"
                        )

                        st.write(
                            "Numéro de réservation :",
                            resultat["records"][0]["id"]
                        )

                except Exception:
                    st.error(
                        "Une erreur est survenue pendant "
                        "la vérification ou l'enregistrement."
                    )


with tab_jour:
    # ==========================================
    # PLANNING DES RESERVATIONS CCF
    # ==========================================

    st.divider()

    st.title("📋 Planning des CCF")

    date_planning = st.date_input(
        "Afficher les réservations du :",
        value=datetime.now(PARIS).date(),
        key="date_planning"
    )

    try:
        charger_reservations.clear()
        reservations = charger_reservations()

        noms_par_id = {
            identifiant: nom
            for nom, identifiant in enseignants.items()
        }

        reservations_du_jour = []

        for reservation in reservations:
            champs = reservation["fields"]

            debut_resa = convertir_date_grist(
                champs.get("Debut")
            )
            fin_resa = convertir_date_grist(
                champs.get("Fin")
            )

            if not debut_resa or not fin_resa:
                continue

            if debut_resa.date() == date_planning:

                reference = champs.get("Enseignant")

                if isinstance(reference, list):
                    reference = reference[-1]

                reservations_du_jour.append({
                    "Salle": champs.get("Salle", ""),
                    "Debut": debut_resa,
                    "Fin": fin_resa,
                    "Enseignant": noms_par_id.get(
                        reference,
                        "Non identifié"
                    ),
                    "Classe": champs.get("Classe", ""),
                    "Epreuve": champs.get("Epreuve", "")
                })

        reservations_du_jour.sort(
            key=lambda r: (r["Salle"], r["Debut"])
        )

        if not reservations_du_jour:
            st.info("Aucune réservation pour cette date.")

        else:
            st.success(
                f"{len(reservations_du_jour)} réservation(s) "
                f"pour le {date_planning.strftime('%d/%m/%Y')}."
            )

            salles_occupees = sorted(set(
                r["Salle"] for r in reservations_du_jour
            ))

            for salle_planning in salles_occupees:

                st.subheader(f"🏫 {salle_planning}")

                reservations_salle = [
                    r for r in reservations_du_jour
                    if r["Salle"] == salle_planning
                ]

                for r in reservations_salle:

                    with st.container(border=True):

                        st.markdown(
                            f"**{r['Debut'].strftime('%H:%M')} "
                            f"→ {r['Fin'].strftime('%H:%M')}**"
                        )

                        st.write(
                            f"Enseignant : {r['Enseignant']}"
                        )

                        st.write(
                            f"Classe : {r['Classe']}"
                        )

                        st.write(
                            f"Épreuve : {r['Epreuve']}"
                        )

    except Exception:
        st.error(
            "Impossible de charger le planning depuis Grist."
        )


with tab_semaine:
    # ==========================================
    # PLANNING HEBDOMADAIRE
    # ==========================================

    st.divider()

    st.title("📅 Planning hebdomadaire")

    date_semaine = st.date_input(
        "Choisir une date dans la semaine :",
        value=datetime.now(PARIS).date(),
        key="date_semaine"
    )

    # Calcul du lundi et du vendredi
    lundi = date_semaine - timedelta(days=date_semaine.weekday())
    jours = [lundi + timedelta(days=i) for i in range(5)]

    try:
        charger_reservations.clear()
        reservations = charger_reservations()

        planning_semaine = []

        for reservation in reservations:
            champs = reservation["fields"]

            debut_resa = convertir_date_grist(
                champs.get("Debut")
            )
            fin_resa = convertir_date_grist(
                champs.get("Fin")
            )

            if not debut_resa or not fin_resa:
                continue

            if lundi <= debut_resa.date() <= jours[4]:

                reference = champs.get("Enseignant")

                if isinstance(reference, list):
                    reference = reference[-1]

                planning_semaine.append({
                    "Salle": champs.get("Salle", ""),
                    "Debut": debut_resa,
                    "Fin": fin_resa,
                    "Enseignant": noms_par_id.get(
                        reference,
                        "Non identifié"
                    ),
                    "Classe": champs.get("Classe", ""),
                    "Epreuve": champs.get("Epreuve", "")
                })

        st.caption(
            f"Semaine du {lundi.strftime('%d/%m/%Y')} "
            f"au {jours[4].strftime('%d/%m/%Y')}"
        )

        if not planning_semaine:
            st.info("Aucune réservation cette semaine.")

        else:
            salles_semaine = sorted(set(
                r["Salle"] for r in planning_semaine
            ))

            # En-tête du tableau
            colonnes = st.columns([1, 1.5, 1.5, 1.5, 1.5, 1.5])

            colonnes[0].markdown("**Salle**")

            for i, jour in enumerate(jours):
                colonnes[i + 1].markdown(
                    f"**{jour.strftime('%a %d/%m')}**"
                )

            st.divider()

            # Une ligne par salle
            for salle_semaine in salles_semaine:

                colonnes = st.columns([1, 1.5, 1.5, 1.5, 1.5, 1.5])

                colonnes[0].markdown(
                    f"**{salle_semaine}**"
                )

                for i, jour in enumerate(jours):

                    reservations_jour = [
                        r for r in planning_semaine
                        if r["Salle"] == salle_semaine
                        and r["Debut"].date() == jour
                    ]

                    reservations_jour.sort(
                        key=lambda r: r["Debut"]
                    )

                    with colonnes[i + 1]:

                        if reservations_jour:

                            for r in reservations_jour:

                                with st.container(border=True):

                                    st.markdown(
                                        f"""
                                        <div style="
                                            background-color: #F5F7FA;
                                            border-left: 4px solid #164B70;
                                            border-radius: 8px;
                                            padding: 10px;
                                            min-width: 150px;
                                        ">
                                            <div style="
                                                color: #164B70;
                                                font-weight: 700;
                                                font-size: 14px;
                                                white-space: nowrap;
                                            ">
                                                {r['Debut'].strftime('%H:%M')}
                                                - {r['Fin'].strftime('%H:%M')}
                                            </div>
                                            <div style="
                                                font-weight: 700;
                                                font-size: 14px;
                                                margin-top: 8px;
                                                white-space: nowrap;
                                            ">
                                                {r['Enseignant']}
                                            </div>
                                            <div style="
                                                font-size: 12px;
                                                margin-top: 5px;
                                            ">
                                                {r['Classe']}
                                            </div>
                                            <div style="
                                                font-size: 12px;
                                                color: #64748B;
                                            ">
                                                {r['Epreuve']}
                                            </div>
                                        </div>
                                        """,
                                        unsafe_allow_html=True
                                    )

                        else:
                            st.caption("—")

                st.divider()

    except Exception:
        st.error(
            "Impossible de charger le planning hebdomadaire."
        )


with tab_absence:
    st.title("🚩 Signaler un élève n'ayant pas pu passer son CCF")
    st.write(
        "Une déclaration par élève. Les informations seront enregistrées "
        "dans Grist."
    )

    with st.form("absence_form"):
        st.subheader("Informations sur le CCF")

        enseignant_abs = st.selectbox(
            "Enseignant",
            list(enseignants.keys()),
            index=None,
            placeholder="Choisissez votre nom",
            disabled=not enseignants,
            key="enseignant_abs"
        )

        date_ccf = st.date_input(
            "Date du CCF",
            value=datetime.now(PARIS).date(),
            key="date_ccf"
        )

        classe_abs = st.text_input("Classe", key="classe_abs")
        epreuve_abs = st.text_input("Épreuve", key="epreuve_abs")

        st.subheader("Élève concerné")
        nom_eleve = st.text_input("Nom de l'élève", key="nom_eleve")
        prenom_eleve = st.text_input("Prénom de l'élève", key="prenom_eleve")

        motif_abs = st.selectbox(
            "Motif de l'absence",
            ["Absence justifiée", "Absence non justifiée"],
            index=None,
            placeholder="Choisissez le motif",
            key="motif_abs"
        )

        commentaire_abs = st.text_area(
            "Commentaire (facultatif)",
            key="commentaire_abs"
        )

        absence_submitted = st.form_submit_button(
            "Enregistrer le signalement",
            type="primary"
        )

        if absence_submitted:
            if (
                not enseignant_abs
                or not classe_abs.strip()
                or not epreuve_abs.strip()
                or not nom_eleve.strip()
                or not prenom_eleve.strip()
                or not motif_abs
            ):
                st.error("Merci de remplir tous les champs obligatoires.")
            else:
                try:
                    resultat_abs = enregistrer_absence(
                        date_ccf,
                        enseignants[enseignant_abs],
                        classe_abs.strip(),
                        nom_eleve.strip(),
                        prenom_eleve.strip(),
                        epreuve_abs.strip(),
                        motif_abs,
                        commentaire_abs.strip()
                    )

                    st.success("✅ Signalement enregistré dans Grist !")
                    st.write(
                        "Numéro du signalement :",
                        resultat_abs["records"][0]["id"]
                    )
                except Exception as erreur:
                    st.error(
                        "Impossible d'enregistrer le signalement dans Grist. "
                        "Vérifie notamment les noms et types des colonnes "
                        "de la table Eleves_Abs."
                    )
