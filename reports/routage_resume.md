# Routage des alertes – bilan

Généré par `python src/routage/router_alertes.py`. Consultants **fictifs**, envoi **simulé**.

Période : changements publiés depuis le **2025-11-25** (76 changements).

| Niveau prédit | Changements | Action |
|---|---|---|
| critique | 62 | confirmation IA ou relecture humaine |
| informatif | 10 | synthèse périodique |
| bruit | 4 | archivé, rien n'est envoyé |

67 changements ne citent aucun dispositif (règles générales BIC) : ils vont seulement au responsable de la veille.

## Charge par consultant

| consultant_id   | role                     | dispositifs_suivis   |   notifications simulées |   en relecture |   dont priorité haute |   informatifs en synthèse |
|:----------------|:-------------------------|:---------------------|-------------------------:|---------------:|----------------------:|--------------------------:|
| C01             | Expert fiscal CIR        | CIR, CICo            |                        5 |              0 |                     5 |                         2 |
| C02             | Expert fiscal CII        | CII                  |                        0 |              0 |                     0 |                         0 |
| C03             | Expert JEI               | JEI                  |                        4 |              0 |                     4 |                         0 |
| C04             | Consultant technique CIR | CIR                  |                        2 |              0 |                     2 |                         2 |
| C05             | Consultant technique CII | CII, JEI             |                        4 |              0 |                     4 |                         0 |
| C06             | Responsable veille       | CIR, CII, CICo, JEI  |                       51 |             11 |                    29 |                        10 |
| C07             | Manager de mission       | CIR, CII             |                        2 |              0 |                     2 |                         2 |

Notifications simulées sur ce lot : **68**. En attente de relecture : **11**.

Journal des décisions vérifié (vérification de la chaîne d'empreintes).

## Lecture

- Les experts d'un dispositif ne reçoivent que les changements de leur dispositif :
  leur charge reste faible et chaque alerte les concerne.
- Le responsable de la veille reçoit la plus grosse charge, car il filtre aussi les
  règles générales. En production, on pourrait lui envoyer une seule synthèse
  quotidienne au lieu d'une alerte par changement.
