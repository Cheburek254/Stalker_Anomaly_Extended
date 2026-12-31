"""Calibrate the reference and the common 3–4 job pace independently."""
from pathlib import Path
import os
from statistics import median, quantiles

import campaign as sim
from scenarios import BASKET, WEIGHTS
from summary_report import write


def compare(game, runs=100):
    pools = sim.economy.reward_pools(game)
    vm = sim.engine()
    rows = []
    for side, entry in sim.ORIGINS.items():
        area = entry['area']
        pool = pools[entry['sample']]
        debt = vm.globals().lz_debtor.profile(side)[0]
        cost = sum(round(9500*sum(vm.globals().lz_market.regional(area, day, k)*w
                                  for k,w in zip(BASKET, WEIGHTS))/100) for day in range(42))
        def estimates(pace, spent):
            amounts = []
            for seed in range(153, 153+runs):
                days = sim.schedule(pool, pace, seed)
                net = sum(sum(x['pay'])+x['loot'] for x in days)-spent
                amounts.append(100*debt/net if net > 0 else 999)
            return amounts
        base = estimates(entry['pace'], cost)
        low, *_, high = quantiles(base, n=10, method='inclusive')
        common = estimates(3.5, 9500*42)
        rows.append([entry['name'], len(pool), entry['pace'], cost, debt, round(low,1), round(median(base),1),
                     round(high,1), round(median(common),1)])
    return rows


if __name__ == '__main__':
    rows = compare(Path(os.environ['LZ_GAME']))
    write('burden35', 'Сколько заберёт расписка', 'По 100 последовательностей наград на группу и темп. Доля платежа от чистого дохода за 42 дня до оспаривания. Показаны 10-й, 50-й и 90-й процентили доли долга на расчётном маршруте. Ориентир для медианы от 60 до 70%.',
          ['Старт', 'Шаблоны', 'Темп', 'Расходы ₽', 'Долг ₽', 'P10 %', 'Медиана %', 'P90 %', 'Общий %'], rows,
          'В последней колонке все работают по 3–4 заказа и тратят 9 500 ₽ в день. В расчётном темпе расходы привязаны к региональной корзине, для четырёх изолированных групп взяты три заказа. Продажа добычи зависит от числа заказов. Стоимость базы, снаряжения и последствия боёв в этом сравнении исключены.')
