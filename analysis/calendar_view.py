from pathlib import Path
import json,calendar,datetime
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib import font_manager,colors,patches

ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'presentation/2026-12-04'
for font in Path('C:/Windows/Fonts').glob('msyh.ttc'):
    font_manager.fontManager.addfont(str(font))
plt.rcParams.update({'font.family':['Microsoft YaHei','Noto Sans CJK SC','DejaVu Sans'],'axes.unicode_minus':False,'svg.fonttype':'path'})
data={r['day']:r['receipts'] for r in json.loads((OUT/'daily_receipts.json').read_text())}
norm=colors.Normalize(0,max(data.values()));cmap=plt.get_cmap('YlGnBu')
fig,axs=plt.subplots(2,3,figsize=(13,8),facecolor='#f5f7fa');fig.subplots_adjust(left=.06,right=.94,top=.79,bottom=.20,wspace=.18,hspace=.4)
fig.text(.06,.94,'购买节律：把月份总量还原为每天',size=23,weight='bold',color='#17324d')
fig.text(.06,.885,'全历史样本 · 每格一天，每天按客户＋小票键计数；首尾月份不完整。',size=12,color='#597084')
for ax,(year,month) in zip(axs.flat,[(2018,11),(2018,12),(2019,1),(2019,2),(2019,3)]):
 ax.set_facecolor('#f5f7fa');weeks=calendar.monthcalendar(year,month)
 for row,week in enumerate(weeks):
  for col,day in enumerate(week):
   if not day:continue
   value=data.get(datetime.date(year,month,day).isoformat());color='#e3e8ed' if value is None else cmap(norm(value))
   ax.add_patch(patches.FancyBboxPatch((col+.03,row+.03),.88,.88,boxstyle='round,pad=.01,rounding_size=.08',facecolor=color,edgecolor='none'))
   ax.text(col+.47,row+.47,str(day),ha='center',va='center',fontsize=10,color='white' if value and norm(value)>.6 else '#17324d')
 ax.set_xlim(0,7);ax.set_ylim(6,0);ax.set_aspect('equal');ax.set_title(f'{year}年{month}月',loc='left',color='#17324d',weight='bold',pad=18)
 ax.set_xticks([i+.47 for i in range(7)],list('一二三四五六日'));ax.xaxis.tick_top();ax.tick_params(length=0);ax.set_yticks([])
 for spine in ax.spines.values():spine.set_visible(False)
ax=axs.flat[5];ax.axis('off');ax.text(.03,.95,'读图提示',transform=ax.transAxes,va='top',size=16,weight='bold',color='#17324d');ax.text(.03,.73,'灰色：不在已观察日期范围\n色深：该日小票数更多\n\n不据颜色推断营销因果效果；\n不把首尾不完整月份直接比较增长。',transform=ax.transAxes,va='top',size=11,linespacing=1.6,color='#43576b')
cax=fig.add_axes([.32,.10,.38,.02]);cb=fig.colorbar(plt.cm.ScalarMappable(norm=norm,cmap=cmap),cax=cax,orientation='horizontal');cb.set_label('每日小票数（张）',fontsize=10)
fig.text(.06,.018,'来源：审查库 transactions · 400,162 名历史客户，8,045,229 张小票；该范围不同于有标签实验客户。',fontsize=9,color='#597084')
fig.savefig(OUT/'06_历史购买日历.png',dpi=200);fig.savefig(OUT/'06_历史购买日历.svg');plt.close(fig)
print('Calendar PNG/SVG rendered')
