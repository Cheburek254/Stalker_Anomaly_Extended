"""One local entry point for the tested archive, reports and playthrough notes."""
import argparse
import hashlib
from html import escape
import json
from pathlib import Path
import release35 as release
from summary_report import OUT

GROUPS={
'Полевой тест':{'playtest':'Карточка ошибки и инструкция','analysis35':'Последний разбор журнала','gallery35':'Просмотр 3D-моделей','pda':'Первоначальный эскиз КПК','downloads':'Пакеты для тестирования'},
'Сборка':{'map':'Карта разработки','wiring35':'Связи скриптов','startup35':'Загрузка и вкладки MT','addons35':'Дополнения и источники','profile35':'Файлы в профиле MO2','engine35':'Процессор и MT','routes35':'Расчёт маршрутов','compat31':'Совместимость'},
'Деньги':{'tender35':'Валюты торговцев','stock35':'Запасы и наценки','debtfx35':'Курсы для платежей','special27':'Тихий и Шустрый','parcel35':'Доставка в убежище','cargo28':'Перевозка трофеев','supplier35':'Импорт и рынок'},
'Сюжет':{'release35':'Кампания из ZIP','burden35':'Нагрузка долга','letters35':'Посредники','family32':'Условия старта','lending33':'Улики и кредит','pursuit34':'Коллекторы','network26':'Покрытие КПК'},
'Мир':{'campaign20':'Экономика кампании','front21':'Контроль дорог','strategy22':'Стратегия','orders23':'Задания и модули','people25':'Жизнь NPC','homes':'Склады и дома'},
'Персонаж':{'health24':'Персонаж и навыки','clinic30':'Лечение','exposure29':'Среда и болезни','wardrobe':'Одежда и карманы','ballistics':'Патроны и защита'}}
CHECKS=[
'Открыть Living Zone с рабочего стола. Проверить LZ Animations с MCM, FDDA, Food 1.2N и диагностикой.',
'Начать новую сюжетную игру за одиночку в DX11. Проверить три вкладки и «Финансы / Сюжет», сохранение и загрузку.',
'Снять показатели кадров на одном маршруте до и после подключения мода. Отметить зависания и вылеты.',
'Выбрать историю и выполнить два оплаченных задания. Проверить суммы и сроки на 7, 21 и 42-й дни.',
'Купить и продать товар, переключить валюту клавишей V. Сверить пачки, остатки, сдачу, комиссию и чеки.',
'Проверить потерю связи, восстановление питания, письмо и отложенный взнос в кассе.',
'Проверить вращение, стопки, снятие одежды с полными карманами и сохранение укладки.',
'Проверить урон по броне и мутантам, трассеры, установку и возврат деталей на базе.',
'Получить ключ от дома. Проверить безопасность по обе стороны каждой границы и при выбросе.',
'Проверить снабжение базы, производство, выдачу из ящика, перенос груза через загрузку.',
'Проверить лечение, еду и разделку. Убедиться, что один предмет списывается один раз.',
'Сопроводить патруль, сменить контроль поста, договориться о проходе. Проверить связь и цены.',
'Просрочить платёж на отдельном сохранении. Получить предупреждения, погасить долг, проверить отзыв.',
'Сверить полевые записи, архив, перевод за главу и эпилог после трёх сюжеток. Записать часы и доход за 42 дня.',
'Повторить контрольный маршрут с дополнениями по одному. Записать версии и конфликты.']


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('tests',type=int)
    parser.add_argument('--profile',action='store_true')
    opt=parser.parse_args()
    version=release.VERSION
    mf=f'LivingZone-{version}-manifest.json'
    info=json.loads((OUT/mf).read_text('utf8'))
    assert info['sha256']==hashlib.sha256(release.ARCHIVE.read_bytes()).hexdigest()
    message='Состояние локального профиля не проверялось.'
    if opt.profile:
        p=json.loads((OUT/'profile35.json').read_text('utf8'))
        mode='включён' if p['enabled'] else 'отключён'
        message=f"В профиле «{p['selected']}» мод {mode}. Версия на диске {p['version'] or 'не определена'}. Диагностика {'включена, файл проверен' if p.get('diagnostics') else 'не подтверждена'}. Пересечений файлов — {p['conflicts']}."
    for name in ('playtest','pda','downloads'):
        src=Path(__file__).parent.parent/'docs'/(name+'.html')
        if src.is_file():
            (OUT/src.name).write_bytes(src.read_bytes())
    groups=[]
    for group,entries in GROUPS.items():
        links=[]
        for key,label in entries.items():
            if key=='profile35' and not opt.profile:
                continue
            if (OUT/f'{key}.html').is_file():
                links.append(f'<a href="{key}.html">{label}<span>↗</span></a>')
        groups.append('<section><h3>'+group+'</h3>'+''.join(links)+'</section>')
    version_data={'version':version,'sha':info['sha256'],'checks':CHECKS}
    html=(Path(__file__).parent/'hub35.html').read_text('utf8')
    for key,value in dict(version=version,archive=info['archive'],manifest=mf,sha=info['sha256'][:16],
                          profile=message,tests=str(opt.tests),files=str(len(info['files']))).items():
        html=html.replace('@@'+key+'@@',escape(value))
    html=html.replace('@@groups@@',''.join(groups)).replace('@@data@@',json.dumps(version_data,ensure_ascii=False))
    assert '@@' not in html
    (OUT/'index.html').write_text(html,'utf8')
    print('Local dashboard',version,len(CHECKS),'checks')


if __name__=='__main__':
    main()
