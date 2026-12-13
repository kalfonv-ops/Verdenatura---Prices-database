"""
probe_orders.py — SONDAGE LECTURE SEULE de l'API Verdnatura
===========================================================
Objectif : trouver quels endpoints renvoient la liste des commandes
confirmées (page /#/ecomerce/orders) et le détail d'une commande.

- Ne crée, ne modifie et ne supprime RIEN (uniquement des GET).
- N'affiche jamais le token ni le mot de passe.
- N'affiche que les NOMS de champs + un court extrait de valeurs.

Variables d'environnement : VERDNATURA_USER, VERDNATURA_PASS
Optionnel : KNOWN_ORDER_ID (n° de commande vu sur le site, ex. 13872507)
"""
import json
import os
import sys

import requests

BASE = "https://shop.verdnatura.es/api"
KNOWN_ID = os.environ.get("KNOWN_ORDER_ID", "13872507")


def login():
    u, p = os.environ.get("VERDNATURA_USER", ""), os.environ.get("VERDNATURA_PASS", "")
    if not u or not p:
        sys.exit("❌ VERDNATURA_USER / VERDNATURA_PASS manquants")
    r = requests.post(f"{BASE}/Accounts/login", json={"user": u, "password": p}, timeout=20)
    if r.status_code != 200:
        sys.exit(f"❌ Login {r.status_code}")
    d = r.json()
    print(f"✅ Login OK — champs de la réponse : {sorted(d.keys())}")
    token = d.get("token") or d.get("id")
    return token, d


def short(v, n=60):
    s = json.dumps(v, ensure_ascii=False, default=str)
    return s if len(s) <= n else s[:n] + "…"


def describe(data):
    """Résume une réponse JSON : noms de champs + extrait."""
    if isinstance(data, list):
        print(f"      liste de {len(data)} éléments")
        if data and isinstance(data[0], dict):
            for k, v in list(data[0].items())[:25]:
                print(f"        · {k} = {short(v)}")
        elif data:
            print(f"        premier élément : {short(data[0], 120)}")
    elif isinstance(data, dict):
        print(f"      objet, champs : {sorted(data.keys())[:30]}")
        for k, v in list(data.items())[:25]:
            print(f"        · {k} = {short(v)}")
    else:
        print(f"      valeur : {short(data, 120)}")


def probe(session, label, path, params=None):
    url = f"{BASE}/{path.lstrip('/')}"
    try:
        r = session.get(url, params=params, timeout=25)
    except Exception as e:
        print(f"  ✗ {label}  → erreur réseau : {e}")
        return None
    tag = {200: "✅", 400: "🟡 (existe, paramètres manquants ?)", 401: "🔒", 403: "🔒",
           404: "✗ (n'existe pas)"}.get(r.status_code, f"⚠️ {r.status_code}")
    print(f"  {tag} {r.status_code}  GET /api/{path}" + (f"  {params}" if params else ""))
    if r.status_code == 200:
        try:
            data = r.json()
            describe(data)
            return data
        except ValueError:
            print(f"      (réponse non JSON : {r.text[:100]!r})")
    elif r.status_code in (400, 500):
        print(f"      message : {r.text[:220]!r}")
    return None


def main():
    token, login_data = login()
    s = requests.Session()
    s.headers.update({
        "Authorization": token,
        "Accept": "application/json",
        "Origin": "https://shop.verdnatura.es",
        "Referer": "https://shop.verdnatura.es/",
    })

    print("\n── 1. Qui suis-je ? ─────────────────────────────")
    me = None
    for ep in ["Accounts/validateToken", "VnUsers/validateToken", "Clients/myDefault",
               "Clients/myBasketDefaults", "Clients/getMine"]:
        r = probe(s, ep, ep)
        if r and not me:
            me = r

    uid = login_data.get("userId")
    if not uid and isinstance(me, dict):
        uid = me.get("userId") or me.get("id")
    print(f"\n  userId détecté : {'oui' if uid else 'non'}")

    print("\n── 2. Listes de commandes (3 éléments max) ──────")
    lim = {"filter": json.dumps({"limit": 3, "order": "id DESC"})}
    lists = [
        ("Orders", lim), ("Orders/filter", None), ("Orders/myOrders", None),
        ("Orders/getMine", None), ("Orders/list", None), ("Orders/confirmed", None),
        ("Orders/getConfirmed", None), ("Orders/mine", None),
        ("Tickets", lim), ("Tickets/filter", None), ("Tickets/myList", None),
        ("Tickets/getMine", None), ("Tickets/mine", None), ("Tickets/list", None),
        ("OrderRows", lim), ("Clients/myTickets", None), ("Clients/myOrders", None),
        ("Clients/orders", None), ("Clients/tickets", None),
    ]
    if uid:
        lists += [(f"Clients/{uid}/tickets", lim), (f"Clients/{uid}/orders", lim),
                  (f"Clients/{uid}/getTickets", None)]
    for ep, params in lists:
        probe(s, ep, ep, params)

    print(f"\n── 3. Détail de la commande #{KNOWN_ID} ─────────")
    kid = KNOWN_ID
    where = {"filter": json.dumps({"where": {"ticketFk": int(kid)}, "limit": 3})}
    where_o = {"filter": json.dumps({"where": {"orderFk": int(kid)}, "limit": 3})}
    details = [
        (f"Orders/{kid}", None), (f"Orders/{kid}/getTotal", None),
        (f"Orders/{kid}/getItems", None), (f"Orders/{kid}/rows", None),
        (f"Orders/{kid}/getRows", None), ("OrderRows", where_o),
        (f"Tickets/{kid}", None), (f"Tickets/{kid}/getSales", None),
        (f"Tickets/{kid}/sales", None), (f"Tickets/{kid}/getTotal", None),
        ("Sales", where), ("Sales/filter", where), ("Sales/getSales", where),
        (f"Tickets/{kid}/getTaxes", None),
    ]
    for ep, params in details:
        probe(s, ep, ep, params)

    print("\n── 4. Documentation d'API éventuelle ────────────")
    for ep in ["explorer/swagger.json", "swagger.json", "openapi.json", "Applications"]:
        probe(s, ep, ep)

    print("\nFin du sondage — copie ce log pour analyse.")


if __name__ == "__main__":
    main()
