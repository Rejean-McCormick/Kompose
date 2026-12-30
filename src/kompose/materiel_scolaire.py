"""Résolution du matériel déclaré, avec partage par créneau et quantités explicites."""
from collections import Counter, defaultdict


def _option_rows(option, articles, multiplier):
    quantities = Counter()
    unspecified = set()
    for item in option:
        article = item['article']
        if item['quantite'] is None or multiplier is None:
            unspecified.add(article)
        else:
            quantities[article] += item['quantite'] * multiplier
    return [{'article': article, 'titre': articles[article]['titre'],
             'unite': articles[article]['unite'],
             'quantite': None if article in unspecified else quantities[article]}
            for article in dict.fromkeys(item['article'] for item in option)]


class AllocationMateriel:
    """Estime une préparation sans créer de réservation."""

    def __init__(self, articles, stocks):
        self.articles = articles
        self.stocks = stocks
        self.used = Counter()
        self.purchase = defaultdict(dict)

    def _key(self, contexte, ronde, article):
        # Un article explicitement réutilisable redevient disponible à la ronde suivante.
        reusable = self.articles[article].get('consommable') is False
        return contexte, article, ronde if reusable else None

    def _evaluate(self, option, contexte, ronde):
        shortages = []
        unknown = False
        for row in option:
            article, count = row['article'], row['quantite']
            stock = self.stocks[contexte].get(article)
            if stock is None or count is None:
                unknown = True
                continue
            available = max(0, stock - self.used[self._key(contexte, ronde, article)])
            if count > available:
                shortages.append((article, count - available))
        return unknown, shortages

    def _allocate(self, option, contexte, ronde):
        for row in option:
            self.used[self._key(contexte, ronde, row['article'])] += row['quantite']

    def resolve(self, records):
        # Donner la priorité aux besoins obligatoires et aux choix les moins flexibles.
        ordered = sorted(enumerate(records), key=lambda pair: (
            pair[1]['besoin']['niveau'] != 'requis', len(pair[1]['besoin']['options']), pair[0]))
        results = [None] * len(records)
        for index, record in ordered:
            results[index] = self._resolve_one(record)
        return results

    def _resolve_one(self, record):
        contexte, ronde = record['contexte'], record['ronde']
        besoin = record['besoin']
        options = [_option_rows(option, self.articles, record['multiplicateur'])
                   for option in besoin['options']]
        result = {key: besoin[key] for key in ('texte', 'niveau', 'portee')}
        result.update(options=options, choix=[])
        if besoin['niveau'] == 'a_preciser' or not options:
            return {**result, 'statut': 'a_preciser', 'motif': 'Précise le matériel avant de retenir cette activité.'}

        evaluations = [(option, *self._evaluate(option, contexte, ronde)) for option in options]
        for option, unknown, shortages in evaluations:
            if not unknown and not shortages:
                self._allocate(option, contexte, ronde)
                return {**result, 'statut': 'pret', 'choix': option}

        if besoin['niveau'] == 'optionnel':
            return {**result, 'statut': 'optionnel_indisponible', 'motif': 'L’activité peut se faire sans ce matériel.'}
        uncertain = next((option for option, unknown, missing in evaluations if unknown and not missing), None)
        if uncertain is not None:
            return {**result, 'statut': 'a_confirmer', 'choix': uncertain,
                    'motif': 'Quantité ou disponibilité à confirmer.'}

        for option, unknown, shortages in evaluations:
            if unknown or not all(self.articles[article].get('achat') is True for article, _ in shortages):
                continue
            self._allocate(option, contexte, ronde)
            for article, count in shortages:
                bucket = self.purchase[contexte, article]
                key = self._key(contexte, ronde, article)[2]
                bucket[key] = bucket.get(key, 0) + count
            return {**result, 'statut': 'manquant', 'choix': option,
                    'motif': 'Complète le matériel indiqué avant cette étape.'}

        return {**result, 'statut': 'manquant',
                'motif': 'Aucune option confirmée. Revois la préparation ou reporte ce qui exige ce matériel.'}

    def approvisionnement(self):
        # Pour du matériel réutilisable, couvrir seulement le pic des créneaux.
        return [{'contexte': contexte, 'article': article, 'titre': self.articles[article]['titre'],
                 'unite': self.articles[article]['unite'], 'quantite': max(shortages.values())}
                for (contexte, article), shortages in sorted(self.purchase.items())]
