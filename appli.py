import streamlit as st
import pandas as pd
import requests
from bs4 import BeautifulSoup
import sqlite3
import plotly.express as px
import os

# --- CONFIGURATION DE LA PAGE ---
st.set_page_config(page_title="Sénégal Animaux", layout="wide")

# --- INITIALISATION DE LA BASE DE DONNÉES SQL ---

def init_db():
    conn = sqlite3.connect('coinafrica.db')
    c = conn.cursor()
    c.execute('''CREATE TABLE IF NOT EXISTS animaux 
                 (nom TEXT, prix TEXT, adresse TEXT, image_lien TEXT, categorie TEXT)''')
    conn.commit()
    conn.close()

init_db()

# --- FONCTION DE SCRAPING (BEAUTIFULSOUP) ---
# Utilise BeautifulSoup pour extraire V1, V2, V3 et V4 [cite: 43, 45, 47, 49, 52]
def scrape_coinafrique(url, category_name):
    headers = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/119.0.0.0 Safari/537.36",
    "Accept-Language": "fr-FR,fr;q=0.9,en-US;q=0.8,en;q=0.7"
}
    response = requests.get(url, headers=headers)
    soup = BeautifulSoup(response.text, 'html.parser')
    
    # Sélecteur basé sur la structure typique de CoinAfrique
    items = soup.find_all('div', class_='col s6 m4 l3') 
    data = []
    
    for item in items:
        try:
            nom = item.find('p', class_='ad__card-description').text.strip() # V1
            prix = item.find('p', class_='ad__card-price').text.strip()      # V2 
            addr = item.find('p', class_='ad__card-location').text.strip()   # V3 
            img = item.find('img', class_='ad__card-img')['src']             # V4 
            data.append([nom, prix, addr, img, category_name])
        except AttributeError:
            continue
    return data

# --- BARRE LATÉRALE (NAVIGATION) ---
# Organisation en 4 options principales + Accueil comme demandé
st.sidebar.title("Menu")
options = ["Accueil", "Collecter les données avec BeautifulSoup", "Données Brutes", "Dashboard", "Formulaire"]
choix = st.sidebar.radio("Aller à :", options)

# --- 1. ACCUEIL ---
if choix == "Accueil":
    st.title(" ***Bienvenue dans la dans mon aplication de collecte de données :*** **Sénégal Animaux**")
    st.image("https://sn.coinafrique.com/static/images/logo.png", width=200)
    st.write("""
    Cette application permet de collecter, stocker, analyser les données de vente d'animaux au Sénégal et de remplir un formulaire de satisfaction.
    - **Source cible** : CoinAfrique (catégories : Chiens, Moutons, poules-lapins et Pigeons, Autres animaux)
    - **Technologie** : Python, BeautifulSoup, Streamlit, SQL 
    """)
    st.info("**Utilisez le menu à gauche pour commencer le scraping ou voir les analyses.**")

# --- 2. SCRAPER AVEC BEAUTIFULSOUP ---
elif choix == "Collecter les données avec BeautifulSoup":
    st.header("Scraping en temps réel (BeautifulSoup)")
    
    # Mapping des URLs du projet 
    categories = {
        "Chiens": "https://sn.coinafrique.com/categorie/chiens",
        "Moutons": "https://sn.coinafrique.com/categorie/moutons",
        "Poules lapins et Pigeons": "https://sn.coinafrique.com/categorie/poules-lapins-et-pigeons",
        "Autres animaux": "https://sn.coinafrique.com/categorie/autres-animaux"
    }
    
    cat_selected = st.selectbox("Sélectionnez une catégorie", list(categories.keys()))
    num_pages = st.slider("Nombre de pages à scraper", 1, 10, 1)
    
    if st.button("Lancer l'extraction"):
        all_data = []
        with st.spinner('Extraction en cours...'):
            for i in range(1, num_pages + 1):
                url_final = f"{categories[cat_selected]}?page={i}"
                all_data.extend(scrape_coinafrique(url_final, cat_selected))
        
        df = pd.DataFrame(all_data, columns=["Nom", "Prix", "Adresse", "Image_Lien", "Categorie"])
        st.success(f"{len(df)} annonces trouvées !")
        st.dataframe(df)
        
        # Sauvegarde SQL 
        conn = sqlite3.connect('coinafrica.db')
        df.to_sql('animaux', conn, if_exists='append', index=False)
        conn.close()
        st.write("Données enregistrées dans la base SQL.")



# --- 3. LES DONNÉES BRUTES (WEB SCRAPER) ---

elif choix == "Données Brutes":
    st.header("Gestion des fichiers existants (Web Scraper)")
    st.write("Fichiers non nettoyés pour les catégories ")

    # Chemin du dossier où sont vos fichiers
    data_path = "data1"
    
    if os.path.exists(data_path):
        fichiers = [f for f in os.listdir(data_path) if f.endswith('.csv')]
        
        if fichiers:
            fichier_choisi = st.selectbox("Sélectionnez une catégorie de fichier", fichiers)
            
            # Lecture du fichier existant
            df_existant = pd.read_csv(os.path.join(data_path, fichier_choisi))
            st.subheader(f"Contenu de : {fichier_choisi}")
            st.dataframe(df_existant)
            
            # Bouton de téléchargement (requis par le projet) 
            st.download_button(
                label="Télécharger ce fichier CSV",
                data=df_existant.to_csv(index=False),
                file_name=fichier_choisi,
                mime="text/csv"
            )
        else:
            st.warning("Aucun fichier trouvé dans le dossier.")
    else:
        st.error("Le dossier /data1 n'existe pas. Créez-le à la racine de votre projet.")

    st.divider()
    

        # --- 4. DASHBOARD ---
elif choix == "Dashboard":
    st.header(" Dashboard des données nettoyées")
    
    conn = sqlite3.connect('coinafrica.db')
    try:
        # Lecture des données depuis la base SQL 
        df = pd.read_sql("SELECT * FROM animaux", conn)
        conn.close()
        
        if not df.empty:
            # --- NETTOYAGE DES DONNÉES ---
            # Extraction des chiffres uniquement pour éviter l'erreur "could not convert string to float"
            df['prix_num'] = df['prix'].str.replace(r'\D', '', regex=True)
            df['prix_num'] = pd.to_numeric(df['prix_num'], errors='coerce').fillna(0)

            # --- KPI : PRIX MAX ET MIN ---
            # On filtre les prix à 0 pour des stats pertinentes
            df_stats = df[df['prix_num'] > 0]
            
            if not df_stats.empty:
                st.subheader("Statistiques des Prix par Catégorie")
                stats_df = df_stats.groupby('categorie')['prix_num'].agg(['min', 'max', 'mean']).reset_index()
                
                for _, row in stats_df.iterrows():
                    with st.expander(f"Détails : {row['categorie']}"):
                        c1, c2, c3 = st.columns(3)
                        c1.metric("Prix Minimal", f"{int(row['min'])} CFA")
                        c2.metric("Prix Moyen", f"{int(row['mean'])} CFA")
                        c3.metric("Prix Maximal", f"{int(row['max'])} CFA")

            # --- VISUALISATIONS ---
            col_left, col_right = st.columns(2)

            with col_left:
                st.subheader("Répartition (Diagramme Circulaire)")
                # Diagramme circulaire demandé 
                fig_pie = px.pie(df, names='categorie', hole=0.3, 
                                 color_discrete_sequence=px.colors.qualitative.Pastel)
                st.plotly_chart(fig_pie, use_container_width=True)

            with col_right:
                st.subheader("Distribution (Histogramme)")

                # Histogramme pour voir la fréquence des prix
                # --- 4. DASHBOARD (SECTION HISTOGRAMME DÉTAILLÉ) ---
            st.subheader("Distribution des prix par catégorie")

            # On s'assure d'avoir des données à afficher
            if not df_stats.empty:
                fig_hist = px.histogram(
                    df_stats, 
                    x="prix_num", 
                    color="categorie",
                    facet_col="categorie",  # <--- C'est cette ligne qui sépare les graphiques
                    nbins=20,
                    labels={'prix_num': 'Prix (CFA)', 'count': 'Nombre d\'annonces'},
                    title="Analyse comparative des prix par espèce",
                    color_discrete_sequence=px.colors.qualitative.Set1
                )

                # Amélioration de l'affichage pour que ce soit plus lisible
                fig_hist.update_layout(
                    showlegend=False, # La légende est inutile car le titre est sur chaque graph
                    margin=dict(t=50, b=20, l=20, r=20)
                )

                # On nettoie les titres des colonnes (pour enlever 'categorie=')
                fig_hist.for_each_annotation(lambda a: a.update(text=a.text.split("=")[-1]))

                st.plotly_chart(fig_hist, use_container_width=True)
            else:
                st.info("Aucune donnée numérique disponible pour l'histogramme.")
                            
            st.divider()
            st.subheader("Aperçu des dernières données SQL")
            st.dataframe(df.tail(10))  # Affiche les 10 dernières entrées de la base SQL
            
        else:
            st.warning("La base de données est vide. Veuillez scraper des données ou charger un CSV.")
    except Exception as e:
        st.error(f"Erreur lors de l'affichage du Dashboard : {e}")

# --- 5. FORMULAIRE ---
elif choix == "Formulaire":
    st.header("Formulaire d'évaluation")
    st.write("Veuillez remplir le formulaire pour évaluer l'application.")
    
    # Remplacez l'URL par votre lien Kobo ou Google Forms réel
    st.markdown("""
    <iframe src="https://ee.kobotoolbox.org/x/C3n1gP1x" 
    width="700" height="800" frameborder="0" marginheight="0" marginwidth="0">Chargement...</iframe>
    """, unsafe_allow_html=True)