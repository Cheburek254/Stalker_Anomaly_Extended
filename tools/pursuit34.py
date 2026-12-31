"""Paired warning and recall timelines including offline gaps."""
import campaign
from summary_report import write

vm = campaign.engine()
scenario = vm.eval("""
function(offline,pay,grace)
    local m,col,p=lz_credit,lz_collectors,lz_pursuit
    local s=m.new(480000)
    local function apply(op,...)
        local amount=m.apply(s,s.next_id,op,...)
        assert(amount)
        return amount
    end
    apply("record","job",5000);apply("record","job",5000);apply("demand")
    if pay>0 then apply("pay","family",pay,pay) end
    local first
    local notices={}
    for h=168,1008 do
        apply("time",h,true)
        local row=p.mail(s,h>=168+offline)
        if row then notices[row.msg]=h-168 end
        local c=s.cases.family
        if grace and c and c.received.reminder and not c.grace and s.clock-c.since>=72 then
            local q=lz_lending.terms(s,"grace","family","bank")
            q.op="grace"
            assert(lz_lending.apply(s,q))
        end
        local a=p.reconcile(s,false)
        if a then
            assert(s.clock>=c.received.final+48)
            local amount=m.arrears(s,"family")
            apply("pay","family",amount,amount)
            assert(not p.reconcile(s,false))
            return notices.reminder,notices.negotiation or "-",notices.final,h-168,a.requested,amount
        end
    end
    error("no order")
end
""")
rows = []
for gap in (0, 144, 216):
    for paid in (0, 40000, 70000):
        for grace in (False, True):
            rows.append([gap, paid, 'да' if grace else 'нет', *scenario(gap, paid, grace)])
write('pursuit34', 'От предупреждения до отзыва', 'Часы отсчитываются от первой просрочки одиночки. Разрыв связи влияет на вручение писем. При переговорах 10% просрочки зачитываются как платёж.',
      ['Без связи', 'Внесено ₽', 'Договор', 'Первое', 'Переговоры', 'Последнее', 'Заказ', 'Запрос', 'Отзыв ₽'], rows,
      'Запрос показывает желаемое число бойцов. Малые долги остаются на стадии переговоров. При длительном отсутствии связи промежуточное письмо может пропускаться. Во всех строках проверен отзыв после оплаты просроченной части.')
