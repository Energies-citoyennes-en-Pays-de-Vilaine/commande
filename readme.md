# Projet ELFE - Controle-Commande

## Description

Ce dépôt contient le code nécessaire au contrôle-commande des équipements domotiques déployés dans le projet ELFE.
Très basiquement, il écoute des consignes en MQTT ou dans une table postgreSQL, traite les états souhaités du système par rapport à une configuration pré-établie, et envoie les ordres d'activation via MQTT.

Pour en savoir plus sur le projet ELFE - _Expérimentons Localement la Flexibilité Energétique_, consulter : https://www.projet-elfe.fr

## Documentation

Ce code est prévu pour fonctionner en articulation avec les autres composants informatiques du projet ELFE (à retrouver dans leurs dépôts dédiés).
L'utilisation de ce code est détaillée dans le ficher "documentation.pdf" présent dans le dépot.

## Auteurs et Licence

- Ce code a été écrit par **Stéphane Godin - Astrolabe CAE**.
- Il appartient à l'association **Energies Citoyennes en Pays de Vilaine** - contact@enr-citoyennes.fr
- Dans un but d'essaimage et de construction coopérative, il est partagé sous licence EUPL v1.2

## Développement

Ce projet utilise [`uv`](https://docs.astral.sh/uv/) pour gérer les dépendances et lancer les tests.

Voici comment effectuer différentes actions usuelles.

- ajouter une dépendance de production :

```shell-session
$ uv add <package>
```

- ajouter une dépendance de développement :

```shell-session
$ uv add --dev <package>
```

- retirer une dépendance :

```shell-session
$ uv remove <package>
```

- lancer les tests automatisés :

```shell-session
$ uv run pytest
```

## Production

### API

L'API Commande utilise la bibliothèque [FastAPI](https://fastapi.tiangolo.com/) qui apporte le serveur HTTP et qui expose les différents URLs.
Elle utilise également la bibliothèque [fastapi-mqtt](https://sabuhish.github.io/fastapi-mqtt/) pour interagir avec un serveur MQTT.

Dans un environnement virtuel contenant toutes les dépendances, l'API peut être démarrée avec la commande suivante :

```shell-session
$ fastapi run --entrypoint maloen_commande.api:api
```

Différents paramètres peuvent être changés en utilisant des variables d'environnement.

| Variable                        | Paramètre                                  | Exemple de valeur                                         |
| ------------------------------- | ------------------------------------------ | --------------------------------------------------------- |
| `PORT`                          | Port d'écoute du serveur HTTP              | `8000`                                                    |
| `MALOEN_COMMANDE_DB_URL`        | URL de connexion à la base de données      | `postgresql+psycopg2://user:pass@localhost5432:/commande` |
| `MALOEN_COMMANDE_MQTT_HOST`     | Hôte du serveur MQTT                       | `mqtt.example.com`                                        |
| `MALOEN_COMMANDE_MQTT_PORT`     | Port du serveur MQTT                       | `1883`                                                    |
| `MALOEN_COMMANDE_MQTT_USERNAME` | Identifiant de connexion au serveur MQTT   | `user`                                                    |
| `MALOEN_COMMANDE_MQTT_PASSWORD` | Mode de passe de connexion au serveur MQTT | `pass`                                                    |

Une fois l'API lancée, la documentation OpenAPI est disponible à l'URL relatif `/docs`.
