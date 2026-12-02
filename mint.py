#!/usr/bin/env python3
"""
Автоминт NFT Seka-Room через Getgems Minting API (без сторонних библиотек).
Документация API: https://github.com/getgems-io/nft-contracts/blob/main/docs/minting-api-en.md
"""
import argparse
import json
import os
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
WORKS_FILE = BASE_DIR / "metadata" / "works_43.json"

API_HOSTS = {
    "testnet": "https://api.testnet.getgems.io",
    "mainnet": "https://api.getgems.io",
}


def build_tasks(works: list[dict], group: str, mode: str, limit: int | None) -> list[dict]:
    selected = [w for w in works if w["group"] == group]
    tasks = []
    for w in selected:
        edition = 1 if mode == "one" else int(w["edition"])
        for copy_no in range(1, edition + 1):
            name = w["name"] if edition == 1 else f"{w['name']} #{copy_no}/{edition}"
            attrs = []
            for a in w["attributes"]:
                if a["trait_type"] == "Тираж":
                    attrs.append({"trait_type": "Тираж", "value": str(edition)})
                elif a["trait_type"] == "Номер":
                    attrs.append({"trait_type": "Номер", "value": f"{copy_no}/{edition}"})
                else:
                    attrs.append(a)
            req_id = f"seka-{group}-{w['key']}-m{mode}-c{copy_no}-of-{edition}"
            tasks.append({
                "requestId": req_id[:100],
                "name": name,
                "description": w["description"],
                "image": w["image"],
                "attributes": attrs,
            })
            if limit and len(tasks) >= limit:
                return tasks
    return tasks


def check_image_url(url: str) -> int:
    req = urllib.request.Request(url, method="HEAD", headers={"User-Agent": "SekaRoomMint/1.0"})
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            return resp.status
    except urllib.error.HTTPError as e:
        return e.code
    except Exception:
        return 0


def load_done_ids(state_file: Path) -> set[str]:
    if not state_file.exists():
        return set()
    done = set()
    for line in state_file.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            obj = json.loads(line)
            if obj.get("requestId"):
                done.add(obj["requestId"])
        except json.JSONDecodeError:
            pass
    return done


def mint_one(host: str, collection: str, api_key: str, owner: str, task: dict) -> dict:
    url = f"{host}/public-api/minting/{collection}"
    payload = {
        "requestId": task["requestId"],
        "ownerAddress": owner,
        "name": task["name"],
        "description": task["description"],
        "image": task["image"],
        "attributes": task["attributes"],
    }
    data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=data,
        method="POST",
        headers={
            "accept": "application/json",
            "Authorization": api_key,
            "Content-Type": "application/json",
            "User-Agent": "SekaRoomMint/1.0",
        },
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.loads(resp.read().decode("utf-8"))


def main() -> int:
    parser = argparse.ArgumentParser(description="Автоминт коллекций Seka-Room через Getgems API")
    parser.add_argument("--network", choices=["testnet", "mainnet"], default="testnet",
                        help="Сеть: testnet (проверка) или mainnet (основная)")
    parser.add_argument("--group", choices=["legends", "chips", "master", "cups"], required=True,
                        help="Какую коллекцию минтить")
    parser.add_argument("--collection", required=True,
                        help="Адрес коллекции на Getgems (EQ... или UQ...)")
    parser.add_argument("--owner", required=True,
                        help="Ваш адрес кошелька TON (UQ... или EQ...), куда придут NFT")
    parser.add_argument("--api-key", default=os.environ.get("GETGEMS_API_KEY", ""),
                        help="API-ключ коллекции (или переменная GETGEMS_API_KEY)")
    parser.add_argument("--mode", choices=["one", "full"], default="one",
                        help="one = по 1 копии каждой работы; full = полный тираж с номерами")
    parser.add_argument("--limit", type=int, default=None,
                        help="Ограничить число NFT за один запуск (например, --limit 2 для пробы)")
    parser.add_argument("--delay", type=float, default=1.2,
                        help="Пауза между запросами в секундах (по умолчанию 1.2)")
    parser.add_argument("--dry-run", action="store_true",
                        help="Только проверить список и доступность картинок без создания NFT")
    args = parser.parse_args()

    works = json.loads(WORKS_FILE.read_text(encoding="utf-8"))
    tasks = build_tasks(works, args.group, args.mode, args.limit)
    print(f"Коллекция: {args.group} | Сеть: {args.network} | Режим: {args.mode} | К минту: {len(tasks)} NFT")
    print(f"Примерная комиссия газа: ~{len(tasks) * 0.023:.2f} TON")

    if args.dry_run:
        unique_urls = sorted({t["image"] for t in tasks})
        print(f"Проверка {len(unique_urls)} ссылок на картинки в GitHub...")
        bad = 0
        for u in unique_urls:
            code = check_image_url(u)
            mark = "OK" if code == 200 else f"ERR {code}"
            print(f"  [{mark}] {u}")
            if code != 200:
                bad += 1
        print(f"\nПример первого NFT:\n{json.dumps(tasks[0], ensure_ascii=False, indent=2)}")
        if bad:
            print(f"\nВНИМАНИЕ: {bad} картинок пока не доступны на GitHub (нужно сделать git push).")
            return 1
        print("\nВсе картинки доступны! Можно запускать без --dry-run.")
        return 0

    if not args.api_key:
        print("Ошибка: укажите API-ключ через GETGEMS_API_KEY=... или флаг --api-key", file=sys.stderr)
        return 1

    state_file = BASE_DIR / f"mint_state_{args.network}_{args.group}.jsonl"
    done_ids = load_done_ids(state_file)
    host = API_HOSTS[args.network]

    sent = 0
    skipped = 0
    for i, task in enumerate(tasks, 1):
        if task["requestId"] in done_ids:
            skipped += 1
            continue
        print(f"[{i}/{len(tasks)}] Минт: {task['name']} ...", end=" ", flush=True)
        try:
            res = mint_one(host, args.collection, args.api_key, args.owner, task)
            nft_url = res.get("response", {}).get("url", "")
            status = res.get("response", {}).get("status", "ok")
            print(f"{status} {nft_url}")
            with open(state_file, "a", encoding="utf-8") as sf:
                sf.write(json.dumps({
                    "requestId": task["requestId"],
                    "name": task["name"],
                    "response": res.get("response"),
                }, ensure_ascii=False) + "\n")
            sent += 1
            time.sleep(max(args.delay, 0.8))
        except urllib.error.HTTPError as e:
            body = e.read().decode("utf-8", errors="replace")
            print(f"ОШИБКА HTTP {e.code}: {body}")
            if e.code == 400 and "top up" in body.lower():
                print("Закончились TON на кошельке для газа. Пополните его и запустите команду повторно — уже созданные NFT пропустятся автоматически.")
                return 2
            return 1
        except Exception as e:
            print(f"ОШИБКА: {e}")
            return 1

    print(f"\nГотово! Отправлено в очередь: {sent}, пропущено (уже были): {skipped}.")
    print(f"Лог сохранён в {state_file.name}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
