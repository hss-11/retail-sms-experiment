from pathlib import Path
import json
import pandas as pd
import streamlit as st
import altair as alt
import sys

ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'results/2026-12-02'
sys.path.insert(0,str(ROOT/'analysis'))
from public_snapshot import check_public_snapshot
st.set_page_config(page_title='零售营销增量分析',layout='wide')
st.title('零售营销增量分析与预算决策')
st.caption('真实历史公开样本的回顾性分析；结果依赖随机分配假设，不代表当前线上收益。')
if not (OUT/'independent_acceptance.json').exists():st.info('结果尚未独立验收。');st.stop()
try:
    if json.loads((OUT/'independent_acceptance.json').read_text())['status']!='PASS':
        raise ValueError('Review not passed')
    check_public_snapshot()
except (ValueError,RuntimeError,KeyError,OSError):
    st.error('结果文件与验收记录不一致，请复核后重试。');st.stop()
quality,effect,policy,decision=st.tabs(['数据质量','实验结果','预算策略','决策证据'])
labels={'random':'随机触达','frequency':'历史频次','value':'历史金额','response':'购买概率','T':'T-learner','DR':'DR-learner'}
with quality:
    q=json.loads((OUT/'stage1_acceptance.json').read_text())
    c=st.columns(3)
    c[0].metric('实验客户',f"{q['rows']:,}")
    c[1].metric('历史特征',str(q['features']))
    c[2].metric('数据验收','通过')
    st.subheader('分组前特征平衡')
    b=pd.read_csv(OUT/'balance.csv').rename(columns={'feature':'特征','mean0':'对照均值','mean1':'处理均值','smd':'标准化差异'})
    st.dataframe(b,hide_index=True)
    st.caption('差异较小并不能证明随机分流正确。首次兑换日期未进入模型，零数量行保留。')
with effect:
    p=json.loads((OUT/'primary.json').read_text());st.metric('购买率绝对差（百分点）',f"{100*p['delta']:.3f}")
    st.write(f"95% 区间：{100*p['low']:.3f} 至 {100*p['high']:.3f} 个百分点")
    methods=json.loads((OUT/'precision_comparison.json').read_text())
    st.subheader('开发样本上的精度比较')
    st.table(pd.DataFrame([{'方法':n,'估计(pp)':f"{100*m.get('estimate',m.get('delta')):.3f}",'标准误(pp)':f"{100*m['se']:.3f}"} for n,m in zip(['未调整','线性调整','树模型调整'],methods)]).set_index('方法'))
    st.caption('pp表示百分点；两种调整均使用交叉拟合。')
    st.caption('三种方法使用同一开发子样本。所有有标签客户在历史参考日前23天内有购买，不代表长期沉默客户。')
with policy:
    p=pd.read_csv(OUT/'heldout_policies.csv');budget=st.selectbox('预设触达预算比例',[.1,.2,.3,.5],format_func=lambda x:f'{x:.0%}')
    st.info('事先锁定的主策略：T-learner，触达50%。下方切换只浏览预设补充结果。')
    selected=p[p.budget==budget]
    st.table(pd.DataFrame({'策略':selected.model.map(labels),'增量/千人':selected.incremental_per_1000.map(lambda v:f'{v:.2f}'),'95%区间':[f'[{lo*1000:.2f}, {hi*1000:.2f}]' for lo,hi in zip(selected.low,selected.high)]}).set_index('策略'))
    st.caption('增量单位为每千名适用客户中额外发生购买的客户数；区间为逐项区间。')
    chart=alt.Chart(p.assign(model=p.model.map(labels))).mark_line().encode(
        x=alt.X('budget:Q',title='触达比例',axis=alt.Axis(format='.0%')),
        y=alt.Y('incremental_per_1000:Q',title='每千名适用客户增量'),
        color=alt.Color('model:N',title='策略',legend=alt.Legend(orient='bottom',columns=2,labelLimit=140)))
    st.altair_chart(chart.properties(height=300),width='stretch')
    st.caption('横轴：触达比例；纵轴：每千名适用客户的估计增量。没有真实成本数据，不声称已测得利润或ROI。')
with decision:
    from decision_support import evidence,cost_scenario
    cards=evidence()
    st.subheader('从效果估计到业务假设')
    st.caption('本页是确定性证据与情景工具，尚未接入大模型；不根据滑块重新选策略。')
    ratio=st.slider('假设：单次触达成本 ÷ 一名新增购买客户的贡献（c/m）',0.0,.08,.02,.002,format='%.3f')
    scenario=cost_scenario(ratio)
    st.metric('每千名适用客户的净贡献 ÷ m',f"{scenario['normalized_net_per_1000']:.2f}")
    st.write(f"{scenario['reading']}；条件区间 [{scenario['interval'][0]:.2f}, {scenario['interval'][1]:.2f}]")
    st.warning('c/m 是输入假设，m 必须为正；结果不包含未观测的投诉、退订等成本，不能称为实际利润。')
    st.download_button('下载带口径和来源的证据卡',json.dumps(cards,ensure_ascii=False,indent=2),'evidence_catalog.json','application/json')
    st.caption('证据卡包含数值单位、分析人群、区间、来源哈希和结论限制，供后续可核验的 AI 解释流程使用。')
