NOVA Lite — préversion macOS 0.1.1-rc.9

Cette édition remplace NOVA Lite. Elle est distincte de l’ancien
ancien installateur NOVA Free et de NOVA Studio : aucun remplacement de NOVA.app.
Le nom interne des dossiers de données Lite est conservé sur le Mac
pour retrouver l’historique, les clés enregistrées et les vidéos.
Ferme Lite avant d’ouvrir Free. Rien n’est copié dans le ZIP depuis ces dossiers.
Suivi Kling réel dans Chrome non validé ; le montage local est distinct.

Consulte requirements.txt. Le lanceur contrôle Python et signale les outils vidéo absents, sans téléchargement. Utilise --check pour vérifier sans démarrer.\n\n1. Python 3.9 ou plus récent (https://www.python.org/downloads/macos/)
et navigateur récent requis. Décompresse le ZIP dans un nouveau dossier.
Ouvre « Lancer NOVA Lite.command » ou, depuis ce dossier dans Terminal :
python3 -B nova_lite.py
Le lanceur ouvre un onglet local privé de session. Ne partage pas son URL.
Ferme le lanceur avec Ctrl+C pour arrêter le serveur. Relance-le pour
obtenir un nouvel onglet. Aucun service permanent ni dépendance installée.

Dans la barre latérale, ouvre Assistant → Modèles et clés API pour
choisir le fournisseur. Studio vidéo regroupe le montage, les comptes
et la récupération des MP4. Application contient les mises à jour.
Replie la barre avec « puis rouvre-la avec ☰ Options.

Mode hors ligne : avant la coupure, installe et lance Ollama depuis
https://ollama.com/download/mac puis choisis Ollama dans Fournisseur.
Actualise la liste des modèles locaux ou confirme le téléchargement de
un modèle de ton choix (Internet requis ; vérifie sa taille). Sélectionne le modèle puis
teste un message. Laisse Ollama actif sur 127.0.0.1:11434. Sans clé ni
passerelle, le chat reste sur le Mac. La vérification GitHub est distincte :
si elle échoue hors ligne, tu peux toujours discuter. Le ZIP ne contient
ni Ollama ni modèle. Avant de changer manuellement de fournisseur, NOVA demande confirmation.
Le fil enregistré reste consultable. Les brouillons et notes sont gardés
par fil tant que l’onglet reste ouvert.

Montage A puis B : les vidéos restent sur ce Mac. Aucun compte,
aucune clé et aucun modèle ne sont nécessaires pour ce montage.

Suivi vidéo : l’état apparaît dans le panneau pendant la récupération.
Le résultat apparaît aussi dans le chat de départ, même
si la barre latérale est repliée. Les MP4 récupérés sont dans
Films/NOVA-Lite. Effacer le chat ne supprime pas les vidéos du Mac.

Reprise vidéo au redémarrage du lanceur :
• Après copie des deux clips, le montage conserve les sources et les étapes
  vérifiées dans un dossier privé caché Films/.nova-Lite-edit-… . À la
  relance, il termine A puis B localement sans interroger un modèle.
  Les copies de travail sont nettoyées en fin de traitement ou en cas
  d’erreur traitée. Une interruption brutale peut laisser des fichiers.
• Suivi Chrome standard : même onglet et même processus Chrome, identifiant stable
  du rendu et délai initial de cinq minutes non expiré requis. Pas de nouvel
  envoi. Un lien collé ou un Space intégré non lisible ne peut pas être repris.
  Si le téléchargement était incomplet, il repart au début du fichier.
• Le bandeau de reprise est indépendant du chat. Fermer uniquement l’onglet
  Lite ne redémarre pas le serveur. Effacer le chat n’annule pas un montage.

Suivi Wan et SoulX dans Hugging Face — extension facultative de développement
1. Conserve le dossier NOVA-Suivi-HF extrait à un emplacement fixe. Vérifie
   sa provenance avant installation. Dans le profil Chrome voulu, ouvre
   chrome://extensions, active le mode développeur puis « Charger l’extension
   non empaquetée » et sélectionne NOVA-Suivi-HF. Une seule installation
   pour les trois éditions de NOVA par profil. Rien n’est installé par le ZIP.
2. Ouvre la page complète du Space ou recharge-la AVANT le rendu, jamais
   pendant. La lecture par Apple Events doit être autorisée dans Chrome.
   Lance le suivi /video wan ou /video soulx et attends « Rendu en cours ».
3. R6 : utilise l’extension 1.2.0 avant de commencer. Elle garde un nombre
   aléatoire dans le stockage local du profil Chrome, sans cookie ni mot
   de passe. Ne désinstalle pas l’extension entre le début et la reprise.
   Même sans identifiant fourni par le Space, attends que NOVA affiche
   « repère local actif ». Garde le même onglet ouvert jusqu’à la fin :
   même si NOVA quitte, l’extension peut mémoriser le chemin non signé du
   nouveau MP4 unique dans ce profil Chrome, avec une référence aléatoire.
   Si Chrome quitte ensuite, rouvre la page complète du même Space dans ce
   profil connecté et relance NOVA sur la conversation initiale. La page
   peut être vide, mais le MP4 doit rester disponible sur le serveur.
   Sans MP4 observé avant fermeture ni identifiant restauré, pas de reprise
   garantie. Les flux SoulX seuls ne sont pas mémorisés. Le repère Chrome
   expire après 24 h et est nettoyé à la prochaine ouverture du Space ;
   « Oublier » supprime le suivi de NOVA, pas le cache Chrome.
   Si l’identifiant est disponible, après redémarrage du Mac, rouvre Chrome
   et la page du même travail dans le profil initial puis relance NOVA.
   NOVA cherche le même identifiant dans les onglets restaurés, sans ouvrir
   de page ni relancer de génération. Le Space doit restaurer ce travail.
   Recherche pendant cinq minutes par reprise, dans les 24 h du départ.
   Si le chemin direct du MP4 a déjà été validé, NOVA peut le réutiliser
   sans Chrome tant que le serveur le fournit. Le dossier privé caché
   Films/.nova-Lite-watch-… contient alors le chemin Gradio non signé.
   Les liens avec paramètres, cookies, flux de session et blob: ne sont pas
   conservés. Une connexion Internet est nécessaire au téléchargement.
   « Oublier le suivi en attente » retire le repère local inactif. Les
   repères expirés sont écartés au prochain traitement, pas en arrière-plan.
4. Pour désactiver ce suivi, désactive l’extension dans chrome://extensions.
Option désactivée par défaut : avec FreeLLMAPI ou OmniRoute, le secours Ollama conserve le contexte récent du chat
et la demande en attente sur ce Mac. En cas de perte réseau, de délai ou
de HTTP 502/503/504, NOVA tente une seule reprise locale : modèle choisi,
sinon le premier modèle local installé. Décoche la case de reprise
pour désactiver ce secours. Après bascule le chat reste sur Ollama. Aucun
retour automatique vers un fournisseur Internet. Les erreurs 401 ou 429
ne déclenchent pas ce secours. Un délai ne garantit pas que le fournisseur
a arrêté de traiter la requête initiale.

2. Pour OpenAI sans passerelle, choisis « OpenAI · direct (facturable) »
dans Fournisseur. Colle ta propre clé API dans Clé API OpenAI, jamais
dans le chat. « Enregistrer la clé » est facultatif. Le champ se vide
après sauvegarde. « Effacer la clé » retire la clé locale. Le contrôle
local ne teste pas le solde. Envoyer transmet le chat à api.openai.com
et peut entraîner des frais. Pas de relais vers ou depuis OpenAI.

Pour les autres fournisseurs : le ZIP contient le chat et la gestion du stockage local, pas les
passerelles. Choisis et installe séparément une passerelle de confiance :
FreeLLMAPI : https://github.com/tashfeenahmed/freellmapi
OmniRoute : https://github.com/cheaper-inference/OmniRoute
Suis le guide officiel, crée toi-même les comptes nécessaires, configure
les fournisseurs autorisés, les coûts et le modèle puis crée ta clé locale.
Aucun compte OpenAI ni FreeModel direct requis. Aucun installateur automatique.

3. Démarre ta passerelle sur 127.0.0.1 (FreeLLMAPI : 31415, OmniRoute :
20128). Choisis-la puis clique sur Revérifier. Le contrôle ouvre et ferme
une connexion TCP sans clé. Vérifie toi-même quel service écoute sur ce port.
FreeLLMAPI propose auto. Pour OmniRoute, saisis l’identifiant exact du modèle
ou combo de ton tableau de bord. Aucun combo universel n’est garanti.
NOVA Lite n’inclut aucun profil privé de passerelle. Sur HTTP 429, aucune bascule de profil n’est tentée.

4. Colle uniquement la clé de la passerelle dans son champ masqué.
Enregistrer la clé est facultatif. Le dossier privé est créé à la demande :
~/Library/Application Support/NOVA-Lite-Private (0700), un fichier texte
par routeur (0600), non chiffré, accessible aux programmes de ta session.
Ne partage pas ce dossier. Le bouton Finder ouvre le dossier, jamais la clé.
Après relance, « Configurée » indique la présence de la clé, pas sa validité.
Le champ reste vide ; enregistrer à vide ne change rien. Effacer la clé
demande confirmation et ne révoque pas la clé auprès du routeur.

5. N’envoie que des données autorisées. Le routeur peut facturer, transmettre
ou conserver le texte. Les messages sont enregistrés dans l’historique local,
séparé des clés. Changer de passerelle ouvre un nouveau fil : NOVA ne transmet
pas automatiquement le contexte d’un ancien fil rouvert depuis l’historique.
La suppression d’un fil se fait dans l’interface après confirmation.
Ne redistribue que l’archive originale sans ajouter de fichiers personnels.

6. La reprise est automatique au sein de la même passerelle et du même onglet,
même si le modèle change. Chaque demande inclut la consigne initiale, jusqu’à
10 échanges récents et la note facultative. Pour les longues réponses, la fin
est privilégiée. Les modèles de la passerelle peuvent recevoir ce contexte.
Efface le chat avant de changer de modèle si tu ne veux pas le partager.
En mode FreeLLMAPI Auto, une réponse partielle signalée par
finish_reason=length entraîne au maximum une demande de suite supplémentaire
(consommation possible du quota). Aucun renvoi sur délai dépassé.
Les étapes non reçues et le raisonnement interne ne peuvent pas être récupérés.

7. Mises à jour • NOVA Lite 0.1.1-rc.9 (préversion)
Au lancement puis chaque jour, NOVA Lite consulte la liste publique des
versions du dépôt mhangtsan080180/nova-free sur api.github.com (sans clé
ni conversation). « Mises à jour » force la vérification. « Télécharger »
ouvre la page GitHub de la préversion ou version Free correspondante.
Choisis le ZIP NOVA-Lite, pas les archives automatiques de code source.
Décompresse dans un autre dossier, conserve le précédent et ferme le
lanceur avant de changer de version. Les clés locales restent hors du ZIP.
Pour revenir en arrière, rouvre l’ancien lanceur. Les brouillons en mémoire
ne survivent pas à la fermeture de l’onglet. Aucune installation automatique.

Interface de chat : « Nouveau chat » conserve les fils existants sur ce Mac.
L’historique s’ouvre par lots de 20 messages, avec une commande pour remonter.
Les icônes sous les bulles copient le texte ou ajoutent une réaction locale.
Maj+Entrée ajoute une ligne ; Entrée envoie. Les brouillons et notes sont gardés
par fil tant que cet onglet reste ouvert. Les clés ne sont pas dans l’historique.

Projets : crée un projet, filtre les fils ou classe un fil existant.
Après confirmation, supprimer un projet efface ses discussions, même archivées ou épinglées.
Les autres discussions et projets restent inchangés.
