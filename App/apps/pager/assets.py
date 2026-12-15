"""Paired, equal-offset GB2312 / ASCII string banks in the app asset sector."""

import sys
from pathlib import Path

common = [
    ("RECALL", "< > RECENT     EXIT CANCEL", "< > RECENT     EXIT CANCEL"),
    ("SET_RIC", "设置传呼号", "Set pager ID"),
    ("EDIT_RIC", "0-9输入 #删 M存", "0-9 ID  # DEL  M OK"),
    ("INVALID", "号码无效", "Bad pager ID"),
    ("BEEP", "只响铃", "Tone only"),
]
tx = [
    ("INSERT", "M插入短语", "M insert"),
    ("EMPTY", "输入传呼内容", "Enter message"),
    ("CHECK", "按 PTT 发送", "PTT again"),
    ("DENIED", "发射受限", "TX blocked"),
    ("GUARD", "保护频段禁发", "Band blocked"),
    ("PERMIT", "有授权按MENU", "Licensed? MENU"),
    ("ONCE", "按PTT单发", "PTT once"),
    ("UPDATE", "请更新固件", "Update radio"),
    ("TIMEOUT", "发射超时", "TX timeout"),
    ("SENT", "已发射", "Transmitted"),
    ("SENDING", "发射中", "Sending..."),
    ("FULL", "内容已满", "Message full"),
    ("HELP", "M号码 #删 PTT查看", "M ID #DEL PTT VIEW"),
    ("M0", "数字", "NUM"),
    ("M1", "英文", "ABC"),
    ("M2", "BP机", "BP"),
    ("K5", "K5", "K5"),
    ("PAIR", "配对", "PAIR"),
    ("M3", "响铃", "BELL"),
]
rx = [
    ("TITLE", "BB  RX", "BB  RX"),
    ("FAST", "1200", "1200"),
    ("SLOW", "512", "512"),
    ("FIRST", "1/2", "1/2"),
    ("SECOND", "2/2", "2/2"),
    ("IDLE", "  POCSAG     512 / 1200", "  POCSAG     512 / 1200"),
    ("FONT", "CN - install font", "CN - install font"),
    ("WAIT", "等待传呼", "On call"),
    ("SETUP", "M号码   *铃声", "M ID   * ALERT"),
    ("SILENT", "静音", "Mute"),
    ("SOUND", "响铃", "Ring"),
    ("NEW", "新传呼", "NEW"),
    ("READ", "已读", "READ"),
    ("NAV", "1中英 <>翻阅 M已读", "1 CN/ABC <> M READ"),
    ("CLEAR", "清空全部传呼?", "Clear all?"),
    ("YES", "M清空  EXIT取消", "M YES   EXIT NO"),
    ("LOST", "内容损坏", "Damaged"),
]
# The first eight are the short messages available on the reference transmitter.
phrases = [
    "请回电",
    "收到",
    "速回",
    "开会",
    "急诊",
    "晚点回",
    "已出发",
    "到家了",
    "原地等待",
    "报个平安",
    "到达集合点",
    "保持联系",
]
zh, en = bytearray(), bytearray()
with Path("pager_assets.h").open("w") as h:
    for key, a, b in common + (tx if sys.argv[1] == "PagerTX" else rx):
        print(f"#define T_{key} {len(zh)}", file=h)
        a, b = a.encode("gb2312"), b.encode("ascii")
        width = max(len(a), len(b)) + 1
        zh += a.ljust(width, b"\0")
        en += b.ljust(width, b"\0")
    print(f"#define BANK {len(zh)}", file=h)
    print(f"#define PHRASES {len(phrases)}", file=h)
    print("#define STRIDE 12", file=h)
    data = zh + en
    if sys.argv[1] == "PagerRX":
        # One bit per pair of septets. Only guess unmarked Chinese when
        # every pair belongs to a common paging vocabulary.
        vocabulary = (
            "你好您好我们大家早晚上下午安再见谢谢不客气祝平快乐新年节日周末幸福健康顺利"
            "世界中华人民共和国北京上海广州深圳天津山东西南北门口路边车站机场地铁停车场"
            "通联信号很好差强弱声音清楚正常收到传呼机手台对讲无线电测试中文汉字消息短发"
            "内容码可以吗明白知道了在这里那里什么时候到哪里有没问题方便请回答回复注意安全"
            "一二三四五六七八九十百千零个点分秒前后左右大小队友等马上来去出回家吃饭下班"
            "开会工作集合联系紧急求助支援医院需要帮助定位坐标频率确认稍后稍等成功感谢哈哈"
            "爱你啊的这是和我他她它们正在用能行已现在今天明天昨天时间天气雨风雪公园入口"
        ) + "".join(phrases)
        mask = bytearray(2048)
        for ch in vocabulary:
            hi, lo = ch.encode("gb2312")
            index = ((hi & 127) << 7) | (lo & 127)
            mask[index >> 3] |= 1 << (index & 7)
        data += mask
    else:
        for s in phrases:
            v = s.encode("gb2312")
            assert len(v) < 12
            data += v.ljust(12, b"\0")
Path("pager_assets.bin").write_bytes(data)

# The TonTo API has no resident IME. Keep the field vocabulary in the asset
# sector. Entries sharing a T9 code are grouped, never silently truncated.
if sys.argv[1] == "PagerTX":
    words = """
    a啊 ai爱 an安按岸 ba把八吧爸拔 bai百白 ban班半办搬 bao报保包 bei北备被背
    ben本 bi必避比笔 bian边变便遍 biao标表 bie别 bing病并冰 bu不部步补 cai才采菜
    can餐参 ce测侧册 cha查差插 chang长场常厂 che车撤 chen晨陈沉 cheng成城程乘 chi吃迟持池
    chu出初处除 chuan船传穿 ci次此 cong从 cun村 da达打大答搭 dai带待代袋 dan单但担胆
    dang当挡档 dao到道倒岛导 de的得地 deng等灯登 di地第低底弟 dian电点店典 diao掉调吊 ding定顶订
    dong东动懂洞 dou都斗豆 du度读堵独渡 dui队对堆 duo多朵 e饿额 er二儿耳 fa发法罚
    fan返饭反翻 fang方放防房访 fei飞费非 feng风封峰逢 fu复服附付福副 gai改该盖 gan干赶感敢 gang刚港岗
    gao高告搞 ge个哥各隔 gei给 gen跟根 gong公工共功供 gou够沟购 gu故古顾谷 guan关管馆观
    guang广光逛 guo国过果锅 hai还海孩 hao好号浩 he合河和喝核 hei黑 hen很 hou后候厚
    hu呼户湖护互 hua话花华化画 huan换还环欢 hui回会汇灰挥 huo火或货活伙 ji机集急记计及几级极际 jia家加架假价佳 jian见间检件建减
    jiang降江讲将 jiao叫交教脚较角 jie接街解节结借 jin进近今金紧尽禁 jing警静经景京井 jiu九就久救旧 ju局聚距具举据 jun君军均
    kai开 kan看砍 kao靠考 ke可客刻科渴 kong空控 kou口扣 kuai快块 lai来
    lao老劳 le了乐 leng冷 li利里离理力李立 lian联连练脸 liang两亮辆量良 ling零领令另 liu六留流刘
    long龙 lou楼漏 lu路录陆炉 ma吗妈马码麻 man慢满 mang忙盲 mei没每美妹 men门们
    mi米密迷 mian面免棉 ming明名命 mu目木母 na那哪拿南 nan南难男 ne呢 neng能
    ni你尼呢 nian年念 nin您 nv女 pang旁胖 pao跑炮 peng朋碰 ping平屏评
    qi七起气期汽骑器 qian前钱千签欠潜 qiao桥巧 qie切且 qin亲勤 qing请清情轻青晴庆 qu去区取曲 quan全
    ran然燃 rang让 re热 ren人任认 ri日 ru入如 san三散 shan山闪
    shang上商伤 shao少稍烧 she设社涉射折 shen身深神什申 sheng生声升省胜 shi是时十事市室试失石师 shou收手守首受 shu书数属树输熟
    shui水谁睡说 shun顺 shuo说 si四思司死私 song送松 su速苏诉宿 tai台太态抬 tian天田填
    ting停听厅挺 tong通同痛 tou头投 tui退推 wai外歪 wan万晚完玩湾 wang往王网望忘 wei位未为尾危围喂
    wen问文温闻 wo我握窝 wu五无午物务误屋 xi西息系喜细希 xia下夏峡 xian先现线县险限 xiang想向响相乡箱详 xiao小消校笑效晓
    xie谢写些协鞋 xin信新心辛 xing行星醒形性型 xu需许续须序 ya呀压牙 yao要摇药邀遥 ye也夜页野业 yi一已以意医衣移亿宜易
    yin音因引银印 yong用永勇 you有友右又油由游 yu于雨预语与余鱼遇 yuan援原员远院元园源 yue月越约乐 zai在再载 zao早造遭
    zhan站战占展 zhang张长涨掌账 zhao找照招着召 zhe这着者折 zhen真诊镇阵 zheng正整证政争 zhi知只址直指至支值 zhong中钟重终种众
    zhou周州 zou走 zu组足租 zui最嘴 zuo左做坐昨作座
    """
    groups = {}
    keys = str.maketrans("abcdefghijklmnopqrstuvwxyz","22233344455566677778889999")
    for row in words.split():
        spelling = row.encode("ascii","ignore").decode()
        code = spelling.translate(keys)
        groups[code] = ''.join(dict.fromkeys(groups.get(code,'') + row[len(spelling):]))
    with Path("pager_assets.h").open("a") as h:
        print(f"#define DICT {len(data)}",file=h)
        for code, chars in sorted(groups.items()):
            for i in range(0,len(chars),7):
                data += int(code).to_bytes(4,'little') + chars[i:i+7].encode("gb2312").ljust(14,b'\0')
        print(f"#define DICT_END {len(data)}",file=h)
    assert len(data) <= 3840, len(data)
    Path("pager_assets.bin").write_bytes(data)
