from pathlib import Path
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib import font_manager

HERE=Path(__file__).resolve().parent
for font in Path('C:/Windows/Fonts').glob('msyh.ttc'):
    font_manager.fontManager.addfont(str(font))
plt.rcParams.update({'font.family':['Microsoft YaHei','Noto Sans CJK SC','DejaVu Sans'],'axes.unicode_minus':False,'svg.fonttype':'path'})
s=pd.read_csv(HERE/'stability.csv');s=s[s.budget==.5];d=pd.read_csv(HERE/'paired_differences.csv');d=d[(d.budget==.5)&(d.right=='full')]
fig,axes=plt.subplots(1,2,figsize=(13,5),facecolor='#f5f7fa');fig.subplots_adjust(top=.78,bottom=.23,wspace=.35)
for ax in axes:
 ax.set_facecolor('#f5f7fa');ax.spines[['top','right']].set_visible(False)
fig.text(.07,.94,'名单更稳定，但收益并未同步改善',size=21,weight='bold',color='#17324d')
fig.text(.07,.86,'原开发集三折 · 固定50%预算 · 主报告A组 · 不重新选择原最终策略',size=11,color='#597084')
for name,label,color in [('mean','均值集成','#168b83'),('consensus','入选共识','#c06e35')]:
 z=s[s.policy==name];axes[0].plot(z.fold+1,z.jaccard,marker='o',label=label,color=color)
base=s[s.policy=='mean'];axes[0].plot(base.fold+1,base.matched_single_jaccard,marker='o',color='#91a3b5',ls='--',label='同训练规模单成员')
axes[0].set_xticks([1,2,3]);axes[0].set_xlabel('开发折');axes[0].set_ylabel('A/B 名单 Jaccard');axes[0].set_ylim(.45,.8);axes[0].legend()
for offset,name,label,color in [(-.08,'mean_A','均值集成','#168b83'),(.08,'consensus_A','入选共识','#c06e35')]:
 z=d[d.left==name];axes[1].errorbar(z.fold+1+offset,z.estimate*1000,yerr=[(z.estimate-z.low)*1000,(z.high-z.estimate)*1000],fmt='o',capsize=4,color=color,label=label)
axes[1].axhline(0,color='#64748b',lw=1);axes[1].axhline(-1,color='#64748b',ls=':',lw=1);axes[1].set_xticks([1,2,3]);axes[1].set_xlabel('开发折');axes[1].set_ylabel('相对完整单模型的新增购买客户/千人');axes[1].legend()
fig.text(.07,.06,'右图为逐项条件95%区间，未汇总相关折的p值；虚线−1仅是预设工程容忍情景，不是正式业务非劣界值。',size=10,color='#597084')
for ext in ['png','svg']:fig.savefig(HERE/f'收益稳定性取舍.{ext}',dpi=180)
plt.close(fig);print('Trade-off figure saved')
