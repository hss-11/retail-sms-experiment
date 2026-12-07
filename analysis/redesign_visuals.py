"""Presentation-only views of frozen results; never train or select policies."""
from pathlib import Path
import sys,json,hashlib
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib import font_manager,patches,colors

ROOT=Path(__file__).resolve().parents[1];OLD=ROOT/'results/2026-12-02';OUT=ROOT/'presentation/2026-12-04';OUT.mkdir(parents=True,exist_ok=True)
sys.path.insert(0,str(ROOT/'analysis'));from public_snapshot import check_public_snapshot
check_public_snapshot()
for font in Path('C:/Windows/Fonts').glob('msyh*.ttc'):
    font_manager.fontManager.addfont(str(font))
plt.rcParams.update({'font.family':['Microsoft YaHei','Noto Sans CJK SC','DejaVu Sans'],'font.size':11,'axes.unicode_minus':False,'figure.facecolor':'#f5f7fa','axes.facecolor':'#f5f7fa','text.color':'#17324d','axes.labelcolor':'#43576b','xtick.color':'#43576b','ytick.color':'#43576b','svg.fonttype':'path'})
BLUE='#245b92';TEAL='#168b83';ORANGE='#c06e35';GRAY='#91a3b5'
primary=json.loads((OLD/'primary.json').read_text());final=json.loads((OLD/'final_result.json').read_text());p=pd.read_csv(OLD/'heldout_policies.csv')
names={'random':'随机触达','frequency':'历史频次','value':'历史金额','response':'购买概率','T':'T-learner · 已锁定','DR':'DR-learner · 补充'}
def canvas(title,subtitle,size=(12,7)):
 fig=plt.figure(figsize=size);fig.text(.07,.94,title,size=23,weight='bold');fig.text(.07,.885,subtitle,size=11,color='#597084');return fig
def finish(fig,name,foot):
 fig.text(.07,.035,foot,size=9,color='#617489');fig.savefig(OUT/(name+'.png'),dpi=200,facecolor=fig.get_facecolor());fig.savefig(OUT/(name+'.svg'),facecolor=fig.get_facecolor());plt.close(fig)
def clean(ax):
 for s in ax.spines.values():s.set_visible(False)
 ax.tick_params(length=0);ax.grid(axis='x',color='#dce4eb',linewidth=.7);ax.set_axisbelow(True)

fig=canvas('短信之后，购买率相差多少？','观察到的差异与估计不确定性一起展示，而不只展示一个显著性数字。')
fig.text(.08,.71,f"+{100*primary['delta']:.3f}",size=45,weight='bold',color=TEAL);fig.text(.40,.72,'个百分点',size=18)
fig.text(.08,.65,f"95% 区间 {100*primary['low']:.3f} — {100*primary['high']:.3f} 个百分点",size=13)
ax=fig.add_axes([.08,.36,.82,.2]);clean(ax);ax.plot([primary['p0']*100,primary['p1']*100],[0,0],lw=6,color='#bfd3e3',solid_capstyle='round')
for rate,label,color in [(primary['p0'],'对照组',BLUE),(primary['p1'],'处理组',TEAL)]:
 ax.scatter(rate*100,0,s=180,color=color,zorder=3);ax.text(rate*100,.26,f'{label}\n{rate*100:.2f}%',ha='center',size=13)
ax.set_xlim(58,66);ax.set_ylim(-.5,.9);ax.set_yticks([]);ax.set_xlabel('客户购买率（%）；点位使用局部刻度，不编码柱形面积')
fig.text(.08,.18,f"对照 {primary['n0']:,} 人  /  处理 {primary['n1']:,} 人",size=13)
finish(fig,'01_购买率哑铃图','来源：primary.json · 历史公开样本；因果解释依赖随机分配等假设，非当前线上实测收益。')

fig=canvas('相同预算下，比较收益，也比较把握','触达 50% 的最终留出结果；主策略在验证阶段锁定，补充点估计更高也不重新选优。')
ax=fig.add_axes([.24,.2,.49,.6]);clean(ax);g=p[p.budget==.5].set_index('model').loc[list(names)].reset_index()
for i,row in g.iterrows():
 color=TEAL if row.model=='T' else GRAY
 if row.model=='T':ax.axhspan(i-.35,i+.35,color='#e0efeb',zorder=0)
 ax.plot([row.low*1000,row.high*1000],[i,i],lw=4,color=color,solid_capstyle='round');ax.scatter(row.estimate*1000,i,s=80,color=color,zorder=3)
 fig.text(.76,.2+.6*(1-(i+.5)/6),f"{row.estimate*1000:.2f}  [{row.low*1000:.2f}, {row.high*1000:.2f}]",size=11,va='center')
ax.set_yticks(range(6),[names[x] for x in g.model]);ax.set_ylim(5.5,-.5);ax.set_xlim(0,35);ax.set_xlabel('每千名适用客户的估计新增购买客户数')
fig.text(.76,.82,'点估计  [95% 区间]',size=10,color='#597084')
finish(fig,'02_策略区间森林图','来源：heldout_policies.csv · 40,008 人；逐项 Wald 区间，未作全模型/预算同时校正。')

fig=canvas('预算变化时，证据如何变化？','色深表示增量点估计；每个格子同时给出区间。绿色边框只标记事先锁定的主策略。',size=(12,8))
ax=fig.add_axes([.22,.18,.68,.62]);order=list(names);budgets=[.1,.2,.3,.5];matrix=p.pivot(index='model',columns='budget',values='incremental_per_1000').loc[order,budgets]
norm=colors.Normalize(vmin=0,vmax=30);cmap=plt.get_cmap('Blues')
ax.imshow(matrix,cmap=cmap,norm=norm,aspect='auto')
for i,n in enumerate(order):
 for j,q in enumerate(budgets):
  row=p[(p.model==n)&(p.budget==q)].iloc[0];color='white' if row.estimate*1000>17 else '#17324d'
  ax.text(j,i-.08,f'{row.estimate*1000:.2f}',ha='center',va='center',size=15,color=color,weight='bold');ax.text(j,i+.23,f'[{row.low*1000:.2f}, {row.high*1000:.2f}]',ha='center',size=9,color=color)
ax.add_patch(patches.Rectangle((2.5,3.5),1,1,fill=False,edgecolor='#32b89a',lw=4));ax.set_xticks(range(4),['10%','20%','30%','50%']);ax.set_yticks(range(6),[names[n] for n in order]);ax.set_xlabel('预设触达比例');ax.tick_params(length=0)
for s in ax.spines.values():s.set_visible(False)
finish(fig,'03_预算证据矩阵','单位：新增购买客户/千名适用客户；括号为逐项95% Wald区间。仅描述预设补充结果，不从最终集挑冠军。')

fig=canvas('一次验证之外，优势有多稳定？','仅原开发集内部的三种划分；固定触达 50%，与历史频次规则做配对比较。')
ax=fig.add_axes([.18,.23,.68,.55]);clean(ax);s=pd.read_csv(ROOT/'audit/finalization-2026-12-03/stability/runs.csv');s=s[(s.variation=='split')&(s.model=='T')]
for i,(_,row) in enumerate(s.iterrows()):
 color=TEAL if row.difference_low>0 else ORANGE
 ax.plot([1000*row.difference_low,1000*row.difference_high],[i,i],lw=4,color=color,solid_capstyle='round');ax.scatter(1000*row.difference_vs_frequency,i,s=90,color=color)
 ax.text(1000*row.difference_high+.4,i,f'{1000*row.difference_vs_frequency:+.2f}',va='center',color=color)
ax.axvline(0,color='#506579',ls='--',lw=1);ax.set_yticks(range(3),['内部划分 1','内部划分 2','内部划分 3']);ax.set_ylim(2.6,-.6);ax.set_xlim(-10,25);ax.set_xlabel('相对频次规则的新增购买客户 / 千名适用客户')
fig.text(.18,.12,'3 次点估计均为正；只有 1 次区间不跨零。',size=14,weight='bold',color=ORANGE)
finish(fig,'04_稳定性证据图','来源：开发侧 stability/runs.csv · 区间为逐项近似区间；重叠划分不是独立重复实验，不汇总 p 值。')

fig=canvas('什么成本水平下，值得继续试点？','锁定的 T-learner / 50% 策略；成本与贡献由用户假设，不冒充实际利润。')
ax=fig.add_axes([.12,.22,.76,.55]);clean(ax);x=np.linspace(0,.08,200);coverage=final['coverage'];lo,hi=final['bootstrap_gain_ci']
ax.axvspan(0,lo/coverage,color='#dbeee8');ax.axvspan(lo/coverage,hi/coverage,color='#f5e8cc');ax.axvspan(hi/coverage,.08,color='#f2ded9')
ax.fill_between(x,1000*(lo-x*coverage),1000*(hi-x*coverage),color=BLUE,alpha=.12);ax.plot(x,1000*(final['gain']['estimate']-x*coverage),color=BLUE,lw=2.5)
ax.axhline(0,color='#506579',lw=1);ax.set_xlim(0,.08);ax.set_xlabel('单次触达成本 ÷ 一名新增购买客户的贡献（c/m）');ax.set_ylabel('每千名适用客户的净贡献 ÷ m')
for xx,label in [(.013,'区间整体为正'),(.044,'区间跨零'),(.068,'区间整体为负')]:ax.text(xx,ax.get_ylim()[1]-3,label,ha='center',fontsize=10)
finish(fig,'05_成本决策边界','阴影来自固定策略500次Bootstrap区间的线性变换；c、m未实测，亦未计入投诉/退订等缺失成本。')

sources=['primary.json','final_result.json','heldout_policies.csv']
manifest={'render_date':'2026-12-04','new_fits':0,'sources':{n:hashlib.sha256((OLD/n).read_bytes()).hexdigest() for n in sources},'files':[x.name for x in OUT.glob('*.png')],'style':'Chinese editorial; explicit denominators and uncertainty; no illustrative stock images'}
(OUT/'render_manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding='utf-8')
print('Five paired PNG/SVG views created from frozen results')
