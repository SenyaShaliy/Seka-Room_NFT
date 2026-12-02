# Seka-Room NFT — картинки и автоминт на Getgems

Репозиторий хранит 43 изображения 1024×1024 и готовый скрипт `mint.py` для автоматического создания NFT через Getgems Minting API.

> Не удаляйте репозиторий и не переводите его в Private после минта — Getgems и кошельки загружают картинки по прямым ссылкам отсюда.

## Папки
- `images/legends/` — «Легенды стола» (10 PNG)
- `images/chips/` — «Королевские фишки» (10 PNG)
- `images/master/` — «Мастер комбинаций» (13 PNG)
- `images/cups/` — «Кубок легенд» (10 PNG)
- `metadata/` — таблицы CSV и JSON-описания всех 43 работ и 499 копий
- `mint.py` — скрипт автоминта (работает на стандартном Python 3, ничего доставлять не нужно)

## Быстрый старт (сначала проверка)
```bash
# 1. Проверить, что все картинки доступны по ссылкам GitHub (бесплатно)
python3 mint.py --network testnet --group legends --collection АДРЕС_КОЛЛЕКЦИИ --owner ВАШ_КОШЕЛЕК --mode one --limit 2 --dry-run

# 2. Заминтить 2 пробных NFT в тестнете
GETGEMS_API_KEY="ВАШ_КЛЮЧ" python3 mint.py --network testnet --group legends --collection АДРЕС_КОЛЛЕКЦИИ --owner ВАШ_КОШЕЛЕК --mode one --limit 2

# 3. Основная сеть: по 1 копии каждой работы (--mode one) или полный тираж (--mode full)
GETGEMS_API_KEY="ВАШ_КЛЮЧ" python3 mint.py --network mainnet --group legends --collection АДРЕС_КОЛЛЕКЦИИ --owner ВАШ_КОШЕЛЕК --mode one
```
