# Batterie de serrure Xiaomi en Bluetooth

*[English version](README.md)*

Cette intégration a été développée pour contourner deux faiblesses du firmware 2.7.0 de la serrure **Xiaomi Self-Install Smart Lock** :

1. **Le mode d'économie d'énergie, censé couper le Wi-Fi, arrête aussi Matter/Thread.** Home Assistant perd alors la serrure et ne peut plus la commander.
2. **Si, comme moi, vous préférez l'appairer uniquement en Matter/Thread dans Home Assistant, il vous manque deux choses :** le pourcentage de la batterie, et la possibilité d'ouvrir la porte quand la serrure est déjà déverrouillée (rétracter le pêne).

Le seul moyen de garder le pourcentage de la batterie était donc de laisser le Wi-Fi allumé en permanence. Or **une serrure connectée en Wi-Fi consomme beaucoup de batterie** : on la vidait pour savoir combien il en restait.

Cette intégration lit la batterie en Bluetooth, en quelques secondes, après chaque verrouillage. Vous pouvez couper le Wi-Fi de la serrure depuis votre routeur, sans passer par le mode d'économie d'énergie : Matter/Thread continue de fonctionner, et Home Assistant connaît toujours le niveau de la batterie.

**Et la cerise sur le gâteau :** l'intégration demande aussi à Xiaomi, une fois par jour, si un nouveau firmware est sorti pour cette serrure. Home Assistant vous prévient comme pour n'importe quelle mise à jour, même Wi-Fi coupé, car la question est posée au serveur de Xiaomi et pas à la serrure. Avec un peu de chance, ce firmware corrigera un jour les deux faiblesses ci-dessus. 😉

Elle ne fait que lire. L'ouverture de la porte n'en fait pas partie : elle ne contient aucune commande pour verrouiller, déverrouiller ou rétracter le pêne.

## Pourquoi le Wi-Fi vide une serrure

Le Wi-Fi doit entretenir jour et nuit son lien avec le point d'accès, même quand personne ne touche à la porte. Le moteur, lui, ne tourne que quelques secondes par jour.

- **Yale Assure Pro 2 :** 4 à 5 mois en Wi-Fi, plus de 12 mois en Bluetooth seul ([source](https://help.butterflymx.com/hc/en-us/articles/52457865398036-Yale-Smart-Lock-Wi-Fi-Connect-Bridge-Bluetooth-Mode-Battery-Life-What-to-Expect)).
- **Yale Assure Lock 2 :** environ 3 mois avec le module Wi-Fi, jusqu'à 12 sans ([source](https://digitaltrends.com/home/how-to-improve-yale-assure-lock-2-battery-life)).
- **Nuki :** de toutes ses liaisons, le Wi-Fi intégré donne l'autonomie la plus courte ([source](https://help.nuki.io/hc/en-001/articles/360017591517-Optimize-the-battery-life-of-the-Smart-Lock)).
- **Xiaomi :** le mode d'économie d'énergie de cette même serrure consiste à couper son Wi-Fi.
- **Ma serrure, Wi-Fi allumé :** environ 0,9 point perdu par jour pour 3 ou 4 utilisations. C'est moins de 4 mois pour une charge complète, alors que Xiaomi annonce 6 mois pour 8 à 10 utilisations par jour.

## Pourquoi pas plus simple

En plus du mode d'économie d'énergie, j'ai essayé :

| Essai | Résultat |
|---|---|
| Allumer le Wi-Fi seulement 30 minutes par jour | La serrure ne revenait pas toujours sur le Wi-Fi. |
| Interroger la serrure chaque minute par le Wi-Fi | Environ 1 % de batterie perdu par heure, porte au repos. |

## Ce que j'ai mesuré

Une serrure, un appartement, décembre 2026 :

| | Wi-Fi allumé | Wi-Fi coupé |
|---|---|---|
| Période | du 5 au 16 décembre | du 26 au 27 décembre |
| Batterie | environ 1 point perdu tous les 4 cycles | aucun point perdu après 7 cycles |

Un cycle est un déverrouillage suivi d'un verrouillage. Les mesures Wi-Fi coupé viennent de commencer : je mettrai ce tableau à jour au fil des semaines. Vos propres mesures sont les bienvenues dans les « issues ».

## Ce qu'elle ajoute

- **Batterie serrure** et **Batterie clavier**, en pourcentage
- **Dernière lecture** et **Résultat**
- Un bouton **Lire la batterie**
- **Firmware**, qui signale une nouvelle version dans les mises à jour de Home Assistant, sans jamais l'installer
- Une lecture automatique une minute après chaque verrouillage, si vous choisissez la serrure à suivre

Une lecture dure 4 à 5 secondes. Si elle échoue, l'intégration réessaie aussitôt, puis une dernière fois 5 minutes plus tard. Elle n'insiste jamais si la serrure refuse la clé.

## Compatibilité

Testée seulement sur la Xiaomi Self-Install Smart Lock, modèle `xiaomi.lock.d100e`, firmware 2.7.0, avec son clavier, sous Home Assistant 2026.12.3. Les autres modèles ne sont pas pris en charge.

Il faut :

- un adaptateur Bluetooth ou un relais Bluetooth ESPHome à portée de la serrure, avec les connexions actives autorisées ;
- [Xiaomi Miot](https://github.com/al-one/hass-xiaomi-miot), connecté au compte Xiaomi propriétaire de la serrure, avec la serrure activée. Il sert à obtenir la clé Bluetooth, puis à demander à Xiaomi la dernière version du firmware : gardez-le installé.

Si Xiaomi Miot interroge la serrure, réglez-lui un intervalle long (par exemple `interval_seconds: 86400` dans la personnalisation de Miot), sinon ces lectures videront la batterie.

## Message à Xiaomi

Cette serrure est une réussite : rapide, et vraiment locale avec Matter sur Thread. Trois améliorations du firmware rendraient cette intégration inutile, et ce serait la meilleure nouvelle :

1. que le mode d'économie d'énergie coupe le Wi-Fi **sans couper Matter/Thread** ;
2. que la serrure donne le niveau de sa batterie **par Matter** ;
3. qu'elle permette de rétracter le pêne **par Matter**, même quand elle est déjà déverrouillée.

## Installation

**Avec HACS :** ouvrez le menu, choisissez *Dépôts personnalisés*, ajoutez `https://github.com/rafieshaki/ha-xiaomi-lock-battery-ble` avec le type *Intégration*, téléchargez-la, puis redémarrez Home Assistant.

**À la main :** copiez `custom_components/serrure_ble` dans le dossier `custom_components` de votre configuration, puis redémarrez.

## Configuration

1. Fermez l'app Xiaomi Home sur votre téléphone. La serrure n'accepte qu'une connexion Bluetooth à la fois.
2. Dans Home Assistant, ajoutez l'intégration **Xiaomi Lock Battery (Bluetooth)**.
3. Choisissez la serrure à suivre, par exemple son entité Matter. Laissez vide pour ne lire qu'avec le bouton.
4. Si un **code de sécurité** est demandé, saisissez-le. Je n'en avais jamais défini dans l'app, et le code que je tape sur le clavier a fonctionné. Un mauvais code n'est détecté qu'à la première lecture (« Clé refusée ») : supprimez l'intégration et ajoutez-la de nouveau.
5. Appuyez sur **Lire la batterie**.

Une fois que tout marche, vous pouvez bloquer le Wi-Fi de la serrure depuis votre routeur ou votre point d'accès. Matter sur Thread continue de fonctionner. L'app Xiaomi n'atteint alors la serrure qu'en Bluetooth, et il faut remettre le Wi-Fi pour une mise à jour du firmware.

## Sécurité

La clé Bluetooth de la serrure permet aussi d'ouvrir la porte avec un autre logiciel. Cette intégration :

- l'obtient depuis votre propre compte Xiaomi, par Xiaomi Miot ;
- la garde dans la configuration de Home Assistant, comme les identifiants des autres intégrations : **protégez donc vos sauvegardes** ;
- ne l'affiche jamais, ne l'écrit pas dans le journal et ne la met pas dans le diagnostic ;
- n'enregistre pas le code de sécurité.

## En cas de problème

- **Serrure non captée :** aucun adaptateur Bluetooth capable de se connecter n'entend la serrure, ou un téléphone y est connecté.
- **Réponse Bluetooth vide** ou **Échec de la connexion Bluetooth :** en général passager. Le fichier de diagnostic indique le relais utilisé.
- **Clé refusée :** mauvais code de sécurité, ou serrure appairée de nouveau depuis la configuration.

## Merci

Rien de tout ça n'existerait sans l'open source :

- [mehesbalazs/xiaomi-scooter-4-pro-2](https://github.com/mehesbalazs/xiaomi-scooter-4-pro-2), pour l'identification Bluetooth de Xiaomi, écrite pour une trottinette ;
- [Alcares/hass-yunmi-kettle-ble](https://github.com/Alcares/hass-yunmi-kettle-ble), pour l'utilisation des relais Bluetooth de Home Assistant, écrite pour une bouilloire ;
- [al-one/hass-xiaomi-miot](https://github.com/al-one/hass-xiaomi-miot) ;
- [Edley2035/cuco-plug-v3-ota-lab](https://github.com/Edley2035/cuco-plug-v3-ota-lab), pour la façon de demander à Xiaomi la dernière version d'un firmware, trouvée avec une prise ;
- [fpxmouse/loock_lock_esp32](https://github.com/fpxmouse/loock_lock_esp32), dont la documentation a aidé à comprendre le code de sécurité.

Le code a été écrit avec Claude (Anthropic) et testé sur ma propre serrure.

Ce projet n'est pas affilié à Xiaomi. Licence MIT.
