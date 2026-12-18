#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""MZ-2500 フォントROM 一発生成（Python版・単体ファイル）

使い方:
    python mz2500_font.py [フォントファイル] [-o 出力ディレクトリ]

例:
    python mz2500_font.py
        Windows の C:\\Windows\\Fonts\\msgothic.ttc を自動で探して、
        カレントディレクトリに KANJI.ROM / FONT.ROM / KANJI2.ROM を作ります。
    python mz2500_font.py msgothic.ttc -o out
        指定したフォントから out/ の中に3種のROMを作ります。

フォントを省略したときの探索順:
    1. C:\\Windows\\Fonts\\msgothic.ttc（Windows標準のMSゴシック）
    2. カレントディレクトリの msgothic.ttc
    3. このスクリプトと同じフォルダの msgothic.ttc

必要なもの:
    Python 3 と fonttools のみ（pip install fonttools）。
    フォントには埋め込みビットマップ（EBDT、8ppemと16ppem）が必要です。
    MSゴシック／MS明朝には入っています。メイリオや游ゴシックのような
    アウトラインのみのフォントでは生成できません。

出力:
    KANJI.ROM   256KB  漢字ROM（非漢字・ANK・MZ-700 CG・第1/第2水準・区85-90半角）
    FONT.ROM      4KB  表示コード順 8x8（charset0/1）
    KANJI2.ROM  128KB  MZ-1R13用（非漢字＋第1水準＋独自記号）
    字形はフォントの埋め込みビットマップと手続き生成（罫線・ブロック等）で
    作ります。純正ROMの字形はコピーしていません。フォントに無い字は ● になります。

🐑 ひつじパワーで生成中 — 草1本で動きます
"""
import argparse
import base64
import hashlib
import json
import os
import sys
import zlib
from pathlib import Path

# MZ-2500 旧JIS割り当て表（segments.json を圧縮して埋め込み。外部ファイル不要）
SEGMENTS_B85 = (
    "c-pMJ*N!CFmY(@4#JT20hK`t5AqnC%yD`&XPdCxc0Z0%7xCr;~2oJ5b)>>;12M+J^WW7SAo4Tr3n6%no#rng{Jdfvi-gIOil-vG("
    "TekHQ|KWfA>A(H?|NMtP{U86X>)-#oKmFt1|Br9~`t<EzfA{Bqi~q-"
    "tPx1frU;m%@pWpuRU;eK@|Lebf`}hC)Q|Gt;`=_tD{GY!4uU+onh4|my@xOn29gY9p<NiG!|GW41|EBm7|GUrq@5}MO``y1+;(rg"
    "ge{aP9?)c>XpWhqk==lBDh2Q_H4%c*H_4ohh_qP9X`}@CL+qK;9|IhD@|K;%ae>=Y1pZ?!i!aw};fB%Pn{asprFOvT0AOG#YfBRq"
    "l!|(smzkk<-B-9`T4d6o#G`N6*=-"
    "|Nm2K1l4{rRUq|J^_QQ%n^eE_xFWfBNHp`p^IMAOHF9<Ny8N{^$SwcmMKFF>r=`I>bI5z1jBR^}W68|E<0g|GU%u?{%|VvG#7auf"
    "?}_yL~OJncWKO?{@o|E56&U@v`=Ax39U9+3jntEOyHciQS5?X18B+b7r_-bCYJc-"
    "(DvY*6Qf(NLmYdC_@x_kb(*Xzz#OVutEtRWH7}v?VGJr%+}TU9kcz%|0rMW>buo`&CS1C?YG+MyVZWp?Y~>?*WBK_)qc$_zFY0r+"
    "|s+%es#|raQ|M@-c~WI{q{O6R?E$r)xN6LetUgUtJM-#>-"
    "=5l2dg=C2tyNcP=W~fLI3rSAFMfxRNS9o_pn*_XU_eP^w8Q*Fj|)wt-JqweXX`)eXX|kZndwuij0xN*4J_)*4J`X>ub4D>1$)}R{"
    "NS8m%cWkeQi?v+LT%Cx7VulwaT<v?JrkmwEw-3uvypdWB$jU=ER{3NvJ^x8o-"
    "AfXm}xo5jwaW(KnX%P1Y?Y>+SxI$^Q3)S?tv;_UrJb^|RMinbp><pAGL@KN~)<epXqxepb1)ezsIFi~YKkGmHJ@(hT-"
    "%?pg=O8yOr2i_*>Ndr6b^rA+3;p$kc<K?oYaha6~lA$5$<!39yw(!R-h#AN-SzB{80zT50C+wUg(%Z^yABo-"
    "^mI;8w=vEN=tWF4~kZn3`{n86myVz9-M8SK}Es#t7cLM*m0E*4uDN*JlTJKe9G9H-"
    "<jOk*YY$Gu)h4KS<@6GGUaf(MeAp?%}@nsGX9IoSEZIJ}v%b)xyLca!`&ziE@z{Ec;@`D^P$^EK;4^RF^ly~waPEjB4ni%rUtVw3"
    "We*rYt8lhv9|R$~bR^>m~rD<q)?A!q;}a-iV_6-"
    "e*^0|}TIqkS9oiH&SY*qQD?zs?rkJJ7GQqh_z!Nwe4NqS<S9*6cOAYWA8vHG9qOn!QH$WGP=2dsSp{@oPo<&`4SAH8Lc9Xry5F`g"
    "Nq3v{!#u%3e+$$`FMfq@V%;u!H?RCso`Z_y0LQ$Y6?T+BaLjn9Y`iS!Syoo7pNy`dSb4wI14Q{mZGm)ghVue;t~Yw^~VVi+X#yQ*"
    "YI^PQx@wW3Cw*;L-6z+kZI&@^WnHmHBdt@-<a9^=sM_-"
    "J{d0yO7Y`*V&WSU379b<s0EK@dJLsR!;WXowiuX6ggyH!0?u=R;I1v4j)^`9X_#+TUoY_TakgbvL>sQJDdC}C;Ek*Cg0RRU;0hC&"
    "f&md0tXTxXrHEOl?LOce!@GI{c&f1lL^bcyTKECcezV@cS{%c?v~E%-7Ou<j%rgTsjc^S_m_KJ16(9tU4L)-)j0^-"
    "r)gTHLE54j*Fya4pYX0^Q`%({M_1O$Yf@IrQ*xFtEo-kCS$oaO+G|eMUh}f{T97lKMVUC367OxGt2e!NVsFlFV%q&-"
    "Zk=_1*bur+rfZFc;x<0Mzv|W3;)_3b>76b7=v$OsVwa8MUFjv#Z?9YO=C<X{?Z}(kl{dF1Z*E`S+=0BgLwR#Yx}QJR{rrjU3}tfo"
    "?e$ETNawmlN_@ZH)_*-|J8Zf4x$XY2irsa8m{#}Qp9A;j(ET}be~#Us6ZhxT{W)`g&fTAjpJyuB9d_BQlKH`3$_IZXX1f-%-"
    "H6$4#cX$CwtF$#gP846%=V;adrrRfzKpN`(!H81_vhOExp9Bok)wm4eVV3K8jPFzX>V3Gaa}f*Wp#pD-ri=dActB-dz-aEdz-bAz"
    "0F$L-ezsc-e#?0Z?iTmZ?iTcouDS`&fjXI(g|u~dWJkMouHODitOy@PMgC?LJdOD06yeE!wV{q-"
    "~k2_FfqnYGnH)Vx@?Bb>I5|z^=mTf*JRYM$*5nGQNJdmeoaRGnvD828TD&RYPRLXTkq`XPrr3H1voI6z<~q^+NWt+rNOwVpY~>DB"
    "i3!3<?eJR_?ov)@HKCp;A`GG!PmTXg0Fe&1Yh&k3BKm76MW5EC-"
    "|C|PVhA^o#1O;I>Fbxbb_yW=>%W%(h0uilbxWmKV=Rip#~vn03ULo;RO{)@Bjk|m>A=OslMi~zZQnS{kLE9$3JQ+*?e`|(x*G!3B"
    "Km76MW52iP@&bY%^lESuxw3m~CFnwjgF(6tgX<*_PF8di|AORkN+B+1Ax;8ws;@^<<dM9m_gph(ZriP=Ns0!G;)CDB*()rkLiZSx"
    "<I{-L~Y)wBDvzZ%eGVE!Nu+>+Op5_QZPoV!Z>g-"
    "l16UNUe9Q);m$_ovQWD)OzP?z2x$%yEDUjo9^9ixj)<P&yM@E>;CMyKl|>_f%|jl{v5eK$L`OG`*Z64oVh>e?$5<fvtFlcd%JBFm"
    "TA39vEG$f?^>*PBi6eW>)na<?!|f!V!cPP-jiDIS*`b?)_Ya!)zo@#YQ1{WdIK5OyL9jN%Kf=^e{S5LTleSA{keC49^9Wt_vgv|d"
    "3Jx?*`wow45paor&&)n*xk0$%d%b}XVxpogjbLWuOJg%K_<L{On3#E@Cq{F6=cFI=!93$39q0NUO^|kf=+k^o$w0D39qMjAZ0x#4"
    "`ql#4^mKp0NBBX7*;6ZgAAsa=BHUtw*1}wpT287nfD4Z?-"
    "gX;E6gO`Q*Zj3g9q^pejfj_Jx$$N9xFYz>gvf@broa+D98j*kO`n56F@;GfPzc_1(^T}G658H0x0MNP|yjWpc6nrCxC)Z0ENT^&^"
    "^$Rez$JmcVf_i1n2>W8C*zVgbpr<V2LR{8me&ewNQ`$Z*k-Y4J9K-"
    "kFB|Svc5eT_X{%a7i8Qo$hcpSalatrenH0lf{gnG8TSi1?iY02FX*^m&~d+@<9<QM{X$~g@9E9x5N_Ca!q9{qlpq3r(4htxR3O0v"
    "45S$5XW351jUHQZW!bJMqkd6F{i2NeMH%&rGU^v))Gx}YUzAb5D5HK+NByFX`b8b}i#qBTb<{8Fs9#Ks`n_H04(HS%3{A*E2_oPJ"
    "9cq9<1rj{KK#F00mhI$#vd7k2nYNQLzbIpVQO5kD>~)H=*D1<grzm@!qU?2wvezl<UZ<#gouck_in`Y+>RzX)d!1rpuhaLbD{VVB"
    "5jkOKLJmq00YB(a0}LvV-~k3w4D+*WCnuIYw%W?Ho$PdqGSL-fqASWoSComaC=*>#Cc2_bbVZryiaOC1b)qZkL|4>_uBa1TQ75`$"
    "VxsHo>rUIwZFHP4G$98ih=3n-r~w8QNbmpyDTeu3wv#i_p8ikYwVlj&MVar4GT#+tzAMUnSCsj#c>nQD_ILNB-"
    "=v#;Tr;%5!+9=`jGy+iUWJ@F_Szb)H@!ytY@^O+8+1O~nDg0&oX<Ame6|7SvyC^OZMgX?qs?a-"
    "Y(C3a^I3+P&oa_{mVxGTVw@T1NR2a2f}?lfj@jWlQU~ey9GZi2I1a=ixW+%HMwIh!AM>|`!MCNKKR?v!S!H*Y&q%MW#d_1<=4TsL"
    "KHI4B*?g`(@0xA)%r@pC_t`w;J|CKGjuJ02?a$$wcCESwU0bdh*MfVvd+xVK{@j-"
    "&hlIVh=*jwOt<Qe8F8kSf>}Tt+pRK=sw&m$(Tb+Kk#p!2Rn|_w1>1SD)ewKylXIYnimSySZdeZ$p?dRb%IDAL$pdGJ6b(9X!u{kQ"
    "o<47EXYyETmCtE}g{(5aGlkwU9)mEW@wMFP(i|@wy>)^X_{#trB&R@+>@UKJf#`$aI-"
    "8g?8PP(S2Jx5&Iu36WjYs|Idns85d5B~PdpZk{7v82z2+rIRN`(^U|-F%sPe>Y#I-`~xbnfG_|W%m8ue3^THH(&Da@8-+=`-"
    "l5w!9LtCi}vAuS+WoJ%d&mAUsmkH{jzEw?w7UX>mEpbxK4w^cjOM*@j6sT=>Q#@qjEfs#4)(mzqR|(B*n9K>>)efJ{xWO(x2^@_4"
    "m*A%Z8c8e3HLxnQ6AoG&^RRT{F#|nP%Tib0DTU6w@4uX^zD-Ct{jYG0j=h-"
    "M=^06Pz5U#EEeH4&6~ZV8`k(9id}$RF21yIEHVn|4akP_O{PP`YZ#Tn}L%4JzZTX{~q_Bf4TUnu(F@)vq3PccVF5kbY-"
    "8=wS7Y7kNf4;KB2q!Pw1B^`-JZ86MB$O=utkQC;5b)<r8|5Pv})Xp=88J_ovh$xzphA9l3*cybje-IzY$fs2q<YaSX2YFSVa)580"
    "#j*&Z$H<FSaWFZFlR{E~Y&%`f?P)BI9+H_b1_chmebXr?K>o937DyJ>zIGSmDbPPe~EK+i8DW}08BW}06{%{0Fx{iD14(x&-"
    "cj#J`9IDUujs2#9lb(oIOu{kQo<47FCFJnK|K(Z0*>;Lo}1N}1oZlGV1F=##Asow4W^Is-"
    "@Dy(dk`fcv+&+xdP&4~whK|Hue#e;iNJh&IdgL_syxL3`Y(K$vBh-WvBptHB)YCQWYKDV=Z@wuHXiU;KEg!tUf&Ln+}JJRluPSXE"
    "xM{WlR9$+8=6JsPjC%+b7T6Lc6&UE(Zw>iB(%j<qcyzUpoW;<fD8?l)<@6NuM&E~3NGjTwjy%3uns?8qMW_7jMn%eAAZMLU2draC"
    "a?f8K_lpzW|NI?YxU<VswSfPXuGMHkTpJO`N*Y(>3+MneHSWUV=r(G!G|LEs%4QTM11Yc+DI2+Fv8|uwkY^Zl=N9)mI{ryAoW^(T"
    "zl0Ufe{vr9Jwk7utY>JO^+x8)aQ+M_ug`=zXAq7X1_96LPdHvqFKe1&WlK+?tTI)|cGav~y2tfn*kOK`bs6c`T7)Zdx82>3{lYjZ"
    "=KYiSNZ8y6E(b#x7HR;IMfBFk&@0~uJ+JCoIII{n4tLWnH-"
    "B$j#ZM3}A1GAM2K617izA{^#ThzRFFe$cLdNEr?JGWx1yKS>oaQ|kuiq7R4#IMXJZ8ea({6-"
    "$i5QQG3paKD~gAFmPP{IcpOfgLhCOd0pG7XoPGn_1w1=ky9vh4@!UgyKsy`IHnqr>ke^OqOQWLuSYlSK=5a}}+Ry_?KmOD-"
    "=4(jEo?!2$*ZG)}uTNozC|x6#6@t2KLdoh`jO_tiCC_Ux-`xPV3X)iv;~{r&Yd-sD)-"
    "!%5M7^DEa$zvr&>2;o}c`8=6t^0fFlEr{N2Cc5iG{BZyGz87!TLWsSCS^HiNEis07X+ht9al^is!3q0bN|)Bf7iZqT7k{_({=EcT"
    "OuG+tZo*!6Fefp@!NH4mak+5`9xm)<hs9#jtNByv>q8#O5QQG3paKD~gAFmPP{IcpOfgM6Ci@WbEivC2CJQHRfgf&JPK@x>md}xM"
    "cXR`z^R04U=%_8l8qanB)_AsK7H?zY-DIJ=*mow2ijvDD*twAY@t8A{c{^7!gFbJY$)en2(qw%plOYdfh(ZriP=Ns0!G;)CDB*()"
    "rkJK3lWE9zZ~v$7j>?DEW-"
    ">SLGm%!!WS1B3Ci6;pGuhbXyUDz13w`ruw#;NJn=+BUn8`dBKlH~$dTl22A5P3<p}T!_CJSfJlAh8%DgO@?AqE{tfF5v|!G#n^@B"
    "jk|m>A=4o2OW5W**sscF6g0N5&CTv}A$!(bA=vWZA;Lqm36c$z(O@l-!x}vf!aSk4N#8_yO&FdVMWvbDzw_jeRobHjxL#2^*N-"
    "YO?mK7vz&!k$7Bh?7}{o=x$X8=HqAU<&DRw<l9L*eSrlLFmOOX+q6o1v=q0|!VBDQ_5%C$1<E2g<2WU7D?!(HhhE=56#vl{!QP_9"
    "n|rh73*?_#3Zig!*;Z7SFS22=cyn)Dd=mV-eHm_NWWy58OU?$5#2npj9G{ZmHlO@VyL(gl0g#6>M4<;Ms6YVhU_%Tml<+|YQ%uu>"
    "$xfP?O!t*?yq#sTD76mj=}O(WM6E5dnteiDpIYK^pUv2WjW4^S_SsC>MTj?lZ{y3U4EePySy<VDiNA7V3-"
    "QfC`D`xbFx$Vmks<%~NETL8a$6OwRP3_}j>eM?v7b_(4U$lU5Hx@fIneNe3M6=dfdov9(Sm&*n%PG;O>)DK`Mqr3S{JX{HF&tS@@"
    "}i}Nalj-nRW4dO92whpS;^DSQ)WR(}695edo%`SbHifs_=e9ySOCM@%JSyi#L8IJC1TWX{)}J3j*>`hA8wP1r-"
    "Q@9c+kUg%Uo<V2Wv4FxlY;ll5d~?UOr*EQ@)o)3$Bdv>PICZ_s+z`K|S?7wcVq?$EX^ZuoM&YvR^=*LB@2=0dUAw%}s#2Iaw7*|w"
    "CHq<0NThOuC@F1_n9pYVw8O7B{nI)tGKIVeE{{GdY(FsML+2N*~(OdAIK(8c;cea~Rw@V#^~^N$MW7i7~SU2J&e-"
    "C)t}iVcTb374Cm^rnxtXoePeIM3yg@zdJS-"
    "`SFW_i;%^ApdIFmR=lHyRUla$v!S`_gt1<dwVkDzvW~&sIMkoNPlXvPUEyolQc#%G{B?dhqmxuj+?xft`Etu?7d{%|M(-"
    "aqFQ)<{}%j1O9bMd9$4o+w=3RY-0l*By18(Kd*;It-JZ$@_EtJ?^fD;#_j*f)+v|DR4UI{9KyPp`;a%O6ni)}q7<3>3dca`@7g89"
    "Zg9{>9Vv07bqel&L>C=&Mb>Ll9-+QfJzPDaGR5nX(-"
    "M?EZaM@GbHsEQ=jvDIEwh0+~w4UH%_uMf1C~M!~NKS{MjhlpTZD(qZgA_>kK!XY(SipdQ#%VTgu#Feo)6xt6<K#p#9D1Yj;Wb{wy"
    "|_`EOT2=C)Q88TcnCj_fB3_z?w%}{*N%Q!<Ys&;jn~@yx6*hsFUv;l#-`*E8{xePOHt!34%-O7J7M3-"
    "NnS1s>|)2e*phGMU`iIe%aW?qUl(Use_it0_-"
    "EoK;9n=cum0ZD_k}uyp$R!CK?MAuLk%#fK!OJtNHI(s2Gf%PxfaYaSU^DU@Bf}Cyc;aoAA2`gu>WSA`|$PMV1e7WyN&IL?NGw%iV"
    "ee~gLaNMCf+uodta=2CuYoG;o80&N*!OzG`DypN59vH3BTL)_6~IjLlbgPf(ZCQhZ<l|fdmgQkYboN45lX${j%uIFj!dMe>Yg<(h"
    "0b|!s@zhQ<g{G4c4gJNrZPJi{8qV&6~rPRyUZnOoic)tV_a?niy>5O$>G;2fxuuNv`8|XXGT}U@qyq`zd8H<e>~v=s^l95CA*a5W"
    "@;3e2~Eu)3jkRJ&5S<|McB4@x|uPhRe6@UfY3rO?WHoHYRRaN?mVf#Ky!IOFQn>Pi+3o9m~d2wkf`gqGwDTlH8I$S#;f)Se=wHar"
    "P-`q;w1miV%YiBtQ>1%-"
    "})_BzS;<1Wb(4hIQ0!xMM&Tp92}^zGvoD?JwDJp1*CG)cm^#8};&bE)&dImg8W#Y@O)Nve1Pi+KDz~aUab~XkWBEE~DPH-YyPFnq"
    "zO|E$K&`j*LMPY7l}3@F52pUQmGq4=|8`i80!-"
    "k8T<VWOX!<bvZe2yZq@Jxy+U&#qGS=s&r@@h5dpJc=s1(t8L3j9nMtER$Joj9Ufhat;P?;R>zOheeO<Wz}r8R8EPe&|E;s5H+?zj"
    "oJ6KM3U_~;9;BcG0kDG&F|1I+2N_H;O*<yjeeQs)0<%oEzGFLv4f78TSH^9hUm3R%Z^RNDd&{<{@FvYk)O(Tp<f<hq^rt1V#NT|C"
    "5pVNRM!a*qPacy+MX>#>$DSuill7;3`;dn+M4<;Ms6YVhU_%Tml<+|YQ%uv&$&7Bn2V@<XVX|<4*^Xuorp;t`mRmA>6_2c<oqk61"
    "=CmIzn>%K-c4Q0pGxOW`u5ZL-d$O#Ew#KBFZOMq}kLyYG>832)50fVA>PeXlc_>2^dXRz&1i%h9#IQmMA7n7aH0|^<-Iou@N-"
    ")D@{!!g}*|zP=qf1-"
    "5`?U@0Wy9Cj%jWG)%Fm0}M)lNs+3kz$%f%bpf04abI3;n1;jTE*g)VO#8`($6)*D?W7a851DU%@&Wr#u#Qc!^a*ujPvRw&_v45pa"
    "ohaIzeGJUc;2KqmJcVL{b15kf=#nv5%cIXwYTRfM)d2A*tS=#F0q-eXX>1(@V7_yoe(fFtwDlV-"
    "^FT0idTz^x1>B3Q2yoZxlNh_r@=AsBO=s*JWfWr(fq(FiP7)Zdx810znW8Qbmqx&hn6b!ESY<W?!f)`=clJN&K`*OPVW~W<kW)iP"
    "#S9IRRv<-Zf5iv<sqRG6fEHAtVnXA0{WmyWkH_B4*U_a^D-`k(|ymLpoP7OlP06yeE!wV{q-"
    "~k2_FfqmtyD{`+dY^ZGlBDmSGP=+Cs4WH07tK}|c17nsSx}Jo^khrH!j8BNZ`g=e+OZL@{AMHG#EOh~bGnn-km4l%){IP2JI}I{I"
    "+d_h|11?Vkah}09?B4f9;BcG0kDG&F|1I+2N_H;O*@m6=6nAn3EwkJ=3gz?i1%t9HvZd!Oj6RlrY~)$C1D=H%8sqxSF5(uI<Y&t;"
    "9L&`FSq25?m<EV1D8pbrC?n`2Eu|ARtSfa-"
    "K#Hs%Y;0XAqqW6K?MR}2ODBop@a`Im|~iCOr}}rKS>(;43mZ97P=Yk+lDJVF{g#_`oxxklI<*-"
    "nzE(f{ERIH=Pmp$n%}lbYDqT7(Z-"
    "BSQoAxqg_T8dy?uO?5pnWFM#Sr6lt*9s9t?RXLlk<Df(it{4mQNFLJ1#aFvT=&m`r{2J3mQM{j7oU!3M^_-"
    "3Gf)eaTD~tiIa7cztBO%$?1+Q`}p-"
    "Op8|R*ge{uGLvn|5mU6am~^pEy9q)E7);<m0tD^TG_BHL+*CWSv!kWg`G?<kUi?~LWgp^=iC?QXF9F`((qYmOKJ5?4gLxzm<1z6A"
    "+F0nQmwV@@{!iciUN)X>BHbIZiS$$g1TF^Ud$Hg<?{U;N=xznUk>sdNq!Z^hk*<ovx4*C;6Y0XXOr)zDI+02+r@u3pe6bm>giaA+"
    "(18T#0f!k}NPz?oFpz+WG1@Utm)5qCb!bP%efW_@%zKaKit1n3MCo5H*xKf*CP$KWn<)1xvH{<*iSjTf6XmUx@$zs2b))XSco>F<"
    "i!xDO-^xUJ_mB*DNEbOo5^4~F2Jj&V8eUL=1P?HffQd2Mu}`<!N7kVk<-"
    "5Wc8*W1>xfbnMhN|e$&bOjdyEJP&Tlkun7f<fNoY`uB#`X;7tI~Zca%tv|<fQw|NQNr^RMw%vh#Zy#^GUbdj&x~5<e>~v=s^l95C"
    "A*a5W@;3e2~Eu)3jr<9yOV)Lo-Yk>{;EJ;LT>p(D`C>*Jv|jcxLNRfBe*D$O)^t7Ol%RZ*tg7Hd&Nyp7W-"
    "|WLx4Z<{!zTCOndLXs~%8TZgr~q$hsb6BBtTLlk<Df(it{4mQNFLJ1#aFvT?Om`r!$Qi(FlWYNo*O;TgGa`11xEF4@mlP%dK73D1"
    "bP2<rDh&G-|QucM|-"
    "DC|{eg%_FNd84{QcjV*^K)4Wyh=?rKPS<~{#>$`b!IqZI(aBV6nc<?3IxCoHpH+(2_IxI#WX+cL)()XXV58?D6>rFubTUZe`VeT{"
    "*~pD@^374U*PgTyP;{)l0yVXmQN};KDXW8sin*eZkJ^eyLpq{9zOH<lO4!zZ+Jz0Xw|9fs+5dZ=uVjoc_>2^dXRz&1i%h9#IQmMA"
    "7n7aH0|^<-JnY)$}E$44^~{-uiC-CU$s;{{^*jeJ03URO%^U$L9Xyn96%ndAXij<6errem~3An8=|viS#Uoe%5LxZL?atclfeuf-"
    "RbRyJ4LK=q3q7(odoCshZ$T*fdmgQkbsFX+A)uA#<dn@Mls69o1GFj-pnMP%l%29*pT(2lY3iUl*}aF(7nx7W3x6_jmnvcH&&N{Z"
    "$c7adh@cp@U|s2hIb>;@!o54DcIeg_8xGOP=gROfDbv)@PY~?cz}TfOpMWneKe}0Q|nM>)U)%b%j4#N3+q04D@5tL0tAFwOX%#JI"
    "Y;_Ow)6IHZ08+R3pV08H+{O#hWbwxWs(X9OR}z@UZtBM=Oj8lDkg2!)06h7bn;M!DD)r&6$pSGY=~in5<bXaifP(0neOhj24#lHB"
    "Jw%7BPY9^j`qY0{m9l8jTc)AdP8<^=3Snd$(GGz{@$5&uPfPU`77d3;P2hZk>vQWtlqc8A1AoZOZO@!C#l}F6D;yjhA8wP1r-"
    "Q@9c+kUg%Uo<V2Wve*krv~fgYV&7&EJrRd;PAxF*LH4{v6%(S7S=^Scs#C+GgBw%-"
    "aSEzl#_&s!(kmoUiStg45|5}Ff^JV_^;7?n=8C4nB{-"
    "bOM~A$>gN)FBK_$UzAr;0GOQfI$TkJitJTVcIa*hb|`Tzzl<hr%$#)u3Ml-G-Rn6y-B;8jz$vYTYLIaCkQ-"
    "~$MGZ{692vpWt}Z4<H}D4fSj#Ty$Ok(AAOcFTRe(_@p<{2Hsnqstg6rJ^M!a69hB9DvXTfr=uRIoIzr&!0tp&8AfRnprM<YNHr}W"
    "nc4_g_tl{`TqPR+yti*R)A@@d>#65CeZitSa<uFC8abeCvQQo$B(Q?VG(RkG1_(a?oq9NHccvn-"
    "h+PO*?psynx^X&wo#s6bR=e#2wJlr5d3n+}x!37a4F+~f;xoBb>J?ZL_<!45XLx0?ES%c#ZThd%x9_wh$QUZsyE!)H$TbbFQEP;^"
    "AvWdGcsP~o}4hK({ddn)c(4#SNxbv#lGCxkPB&?GW2IUkX1|3L%9&nh!g%n2U;DQL2n4%5q=%JR>vhB<$YZ%U(^L}_ZW0rc`wXWl"
    "i8F1R#O2jy%FKc)vkK;)^B>sIH%6eN;M!pNnx*cv;<V4%nS&h0ajXg@2xaC4c{FA(rMtIH1ZN0auS!E{Fvtm6FGe6Lop0ynzaBzV"
    "H4IB{AHm%ZL+|mzUYV~FXdUQ&~-mGuM+ncgswq_Uc-rJyTR3s-"
    "<NrGidlE$kn!LsA#dgM>qr035`yq&+KXVzN<>D7;7jbLtHtZ`VAGwYj|gf-"
    "G(PpCr}nvjDMM8FR^)BuADBzS;<6vMP&u&X8p(}NkQ+nZ&u;7;yz@0YA|KUun%pk~+b;pn&x!($dU5Uz~b!OWpu2!%&>ArzizJo<"
    "}zWNymAOmwdoLL+hwAJ%ned6B#c{gjTSLLSNxg&w4!0s*jt4Kb`x!Uq{lF-;p5)3X|>2b|f(M(mEkuh<oyKW)j{{d&%Z<K-"
    "pmVq1Az$rLO!$3K;94_DH~Y8sDzbgQSI66g_b<@5?~M-Hr4CEG*e<vtlz(3L(5aPm-wDD)r&6$pSGY=~in5<bXaifP)gm<E4zN?q"
    "VgljUrq;^i#4q33E%x_P1`juRC-u=a*+XX(vbX$Wt1!nOjNmh{0pQHRVIDT3gaH7C=M1{YLs#AIXFN$2!*02PW5gAOD>4>-"
    ")=LJA~!fPn-|jM0vHbRQ|jg*!8<3;VmP;v;)x<KA%1?hr;!Z9g!2Zp+V2^F$A}E+jVR$(En1Vv>-"
    "ecQ`&tY)*J8SslWgZ5j7orZv^hPSQT<*eN8T1|etwA9A4K1r<o}00Rk_7^5Bg=x$gl3U_9dR*c5(>?m#N+4lKcb8-<bTZJd-"
    "J|(;F@y5*|(;L6B?(<|W=-#W$QU0U&GyBhzdXzROi;4-!4I11P<zS}rkc=8g-}fL7Wr#u#Qc!^a*ujPvRw&_v45pZ-"
    "9h2#HTgnJ$nJhfCdLrS8m~3e>>FwQ-"
    "_6%@8=6CT=+M(`liQ3%)JxR1su4*6A#IAirQ?K?BtvpL^EpuM;&Lk7K_i!cqglE0(c$EVHzak4Af376=yz9xr3Ek=1KcGVmFsxug"
    "2pm`dfdT~0#|^je=5Lz4dEH}5;o_|C#ecH!yP#@CR)U)m+hcB9lAW+%*&o8<mN-sWlu5WWZp+YPJDv$2B<FWjdC(MeLmC())`|2M"
    "zVR$kCXMImq<?(6RuJ+~hA8wP1r-Q@9c+kUg%Uo<V2WwlF_~_jrCM>8$r`WfI8m`h&6IfeO<GL9cPL31-"
    "o(4_O)@qYHf$ZbePHX*<8fJsPDwqoU|W1B!{c?0>DNS)XAd%imXm`}Z@MTE@=%5-^dJQl2!I`Ih+%~iKFDB-"
    "Y1%QF?#`t|ai+<h%;!3~7`7|lXFJJh)NCEvcoUQ5mgGp<%Ex)7VH*QWRt>=$*^n`CM6(T5C92;Wm#RkI#E$x0PbIB1(3>9i*4^%F"
    "*nR!GE@g)E9&_}7!wfE@K!OJtNWjDx?U+aR;!<w8Go#+JH))9$ym{$GYjO*}ZdHuDJ#)zP&TJj(ovleK6U)8nJ!k@`hXXOm!-"
    "JUQNwx;wv);l#FU#@Ob8>Cd*PD(zc9Kwo5Hx@fIneNe3M6=dfdov9(T;s|=Pgy1J2T2odasMN^UjMCOUeA-"
    "{gDMb+;U+}c=yTS*6fSqSuEIyw^XzdZ{=3jp=)OvaJ(hkxa|d5LL8_+^VNndA#RV84)k5A5f6DNLlk<Df(it{4mQNFLJ1#aFvT=&"
    "nCwHyf)rQIGMRsOWF~tQ$BE}P+vd$$ELX5BPA*&KkQp3`zw?b9mISwwbNqHuCaJr1nWXNoWRl9w$t0C4YG9D&94{o}A_qRDOolv^"
    "AqqW6K?MR}2ODBop@a`Im|~iCOs2bWsi~Z0vamF3TZgh`GYu=pwiFz*ihJSKs4WGzWGQ%RRXf7#ZCeW7yxL7&Q9>o7l2q-"
    "8hQ(yTW?hzo)mOPUbvNg%E0&T)pa%L<CPN;|5QQG3paKD~gAFmPP{IcpOfgM6CesbNlv2(zS>#T2+>6_{L*(dW(KhHVV44_l%ed%"
    "`SYQw(VB91&DNzMGb2czmCB2hh-;~3Yt7GY9H3{^Ho}XkAD^+C@tGpzm3c7pKNljf!AEyja=s^l95CA*a5W@;3e2~Eu)3jqU-JnY"
    "a<;=Nk$~?-vm6~n1j;y*`<nET;hkj=cnUOmIas%U-CC~6*Z7CSK8V4kvRJZ54ocsGlJ@-"
    "Erhs>ZVKD6Q6YcigoBOTZ36d?v3NPr%2n8Ae<Nbmpy378n89rNf(gp@1l%qUmnyG^=#FPnC--*~Z{Ti%LzjIGHD#kPb?IgczdAX-"
    "Ioe@HVeEJ_AMf3d7#`{IA(Z)>rI2iZ^s3v)^Pr0ZTG2{i~o1Ne{w4KJubf(IB#z{D6o?1J8#9q1wDiaN8ZEZkaXTR41fwmK`M3L2"
    "!N<=v0@UHp@FzN+4qsPS@MvAtbQg6$?GC*o|`zMeZf(DoiAwaUY}d_5adK*_(Bg0;cajdbWu$sHe32Fnd6<MXK!2LtJ1SI(W+Q3D"
    "Jsm=FR77C@i?LGy9LExh@=W^Z11-cs-"
    "<>w5`zHpI8k&bPeh1Mz>iYgVstXVxj$I@BxMHLJfWv0O6}7__x6!|lFU$2%8q7q2EM+Wp}%>D%L4ifpr%DzT9IqLGI(M4<;Ms6YV"
    "hU_%Tml<+|YQ%uv2$#gd^<%+UQ=AYfj*1^uV0vC<uW=J<SaYK}|t;6P=+z{=HW67Bf$MfT|b-2`=m8-I-"
    "+0pZ@S8?EtmNm*`Sk|H5>S3xFL&k9IuGyS2M4<;Ms6YVhU_%Tml<+|YQ%uv2$#jD*<%%**=Dt6-"
    "=c*ms*1@GVb_W_|N!7k)MPsAIW9wy`mP6RzH=nYwaBID6TFMo9n(f)!kZPa7w(Rzz2Z@+$)HJMncqCOuB5g7!4`ql#4^mKp0NBBX"
    "7*;6ZgAAsarVW#Qh-{E@MOh~ErX}sOJ6&}vkHte97*}WQOl89c#^89+dfAyBNd~vJ+lxl6*r&fGL9WrcoT&t-"
    "Qi<6cm3vsvx#!W#lGl0PmT~Ef`c4sI(18T#0f!k}NPz?oFpz-pTD!+<Y98H;OG%&3jB+C0g*cd0@69CB=VlVgRpdLrGk45&ZoMd+"
    "w<K-"
    "Rirth2%TkIlx)8@@e{58?2BT%^MduQ$6)cM%yuUP^v`_k`3`wX#2pYhL9B6n!1rj{KKmsPl_+k6>Wri$B!Jy8JQU{I4VOv%dBvsL"
    "b)o1gruB4=%WUZXGU7SB>d2jqJyMqaaY|$4?$XQ9?%GT0*&KG3BdoIZF*0R*52+#Fq{3hW<+nr9QhdP9z2{|Z11pJ^w4KS!cf(IB"
    "#F-"
    "#i<`_P|c9hg=ArSxbgCA+o`^j(0N>s!mV4)o6xKB7J8r7_RsaXg8K#J_JtS!YYiaPG1tPvgZdBO0%EN8YH_B}>_}#zH@8NTB#Bc?"
    "&x-"
    "7_aD(XGe4L93<aUx&|wRz`+F)G;lyb+q6o1aZ5kE$?VGvS&&jeS>K9xAf5ZbBFMb6N$K3?ckMkEBz=mUs?`^)bLZ@8$RD*kao-"
    "h}#u{g`0QKjk_@X~wlRd-"
    "2q3jvf*EA2=b|QczU91&#2tyNcP=W~fL5CV(P=N#wFpy%HHVmeRHc}}l%V7T5i>+lY?c_QbE7@hko)tI^4y^QIaPw$uncF2<%bdv"
    "a(^6W6gA&pZ4&A6v*}Uu+j`T+S=t#HV`!X6Ik0wGI(v^ZxhcGlD2PKGrA9Sbz1{Fx~00Sw8X~ST8iX)YBvJ4iUoZBhRjYa&0H><Y"
    "ATN$-O&>hRL;-"
    "6hedDE(lcUFC;@n#i_z0#!iFo{9&E}o@_l`7K1M)T6cmJ&xx{T=DB3MU9H$Up(`aDxmjpfExQ7euhc6m1ws538hHPiI!So>MFA;l"
    "ETRD9A1ng36oqplL}@v>;xYI}+!-Yrf54PQ5a7+JlDlB4K(~deGat-mvN+)>A!Uos6I$rwB3VKmzoD!wfE@FhU0xM6kpZZCFPSw4"
    "|C$XI8nM*9q%7XSVW;ZY`5@;2ijHVHKau^D#@`w_<hd8jnRg(3-"
    "fiuCpOmKHjdn)13@!+LT@CI)!1e)RS%!UK4ff271zYzMMLQp$R!CK?MAuLk%#fK!OJtNHI(s2Gip#shN{yuwed8#=2w4b7S##;jD"
    "!X1Q&MU<K?aJpucfzySfo^G`X^D>EWDi6&~d#JaqZXF<4nQ+LwdsgRTkg?~*ApKXs;46U|eE!<~OPQRqPmDi8oW*bu`CC47*<6w|"
    "a}F+I(aqB&U>^U3??D*o9WL$GV{=)tYIn}oTNU4&~j*cVAAmA5oE;fjQ;7LKKh<u=q?OJ*nU@>#mrn)pNp`B%9Qs@x?lHjqwp<K&"
    "?XQRqPmDi8oW*bu`CC47*<6w|a}u@8YBQZ^^cWKqeYsiGk}Gmb_jzkPMjmh2a@WPiP~PF8%9QBex`PRvWnwu)TB3`+_DfAvaB5{&"
    "4r>X8N`YRb05^JHvJZ@P}HlZP@yp$93bKmhDuLkugF@IeMsOw*3ZbVn|AbFxepmL$6M-"
    "b&m@rD<CO?pxsxZ*W@f%@)Kj{8$3R>$b}pw>V_~P^w4-_ow1+vMO2jyp<0=ky?;-"
    "DjD<EnJ!0#BE+Br3D5%$Gq{if2_9e|0TW}iV;((Lkh(dY8Fh0!cWlGxb7dRfhjl4Fb#BY@L5pznt9B9Y-"
    "&zo9aFDZ8Eqvy1+A3&hxKxP<>Qc%m9FmaUup)kT;dIioxGU|ng(TD<1P$Or4m7-"
    "=0tp^qAORC&v|}GVq>#Efommw<w#wFh_O5LUb#8|g;gdM-zg|fCJR9+%lH>#~oyuWx*(Ry7oZmNIB%x@dHX+@oRMJekvW4>Aq)?b"
    "&8Bf}(FXj4!Jd_~{JxD<X0$>LlVpySs4>Fiyns!X4#}raGC(C61#;l~zld@Eg67oAH>GK}#d_NkJrTd7~BAA%9NosdVCaJniQV$X"
    "_AMCA3_j;6!hrzX;@@+|e`=Gp$jD$&hYatJ1h(ZriP=Ns0!G;)CDB*()rkJK3lj%W))Xm8<nKvZvCR>(*A*@^4-"
    "bP(qgKl1IL|ojneewFK?Tb&WBtck_iXI1bEfZYUw7tig@laF2?ny2g|9n__*~3jTJf<UE-owd58KTgG6jUGpcCaCa6-"
    "xLZgDIwI$7FhZA$4;yd)c!^H2F32<_cDH^==oN-"
    "h)LnMJ}a)>t*F38yGjO_?stJGhSs)mx4L1QL0rWR%E~BKWfE~=X>d852=Wzbag7^p$t*zK?*7m06W+a!wMyQkiitwv|}<o(~!D3S"
    "tbi=*JiSnM=2bBVRPAn`9y{%a;7nIByOyBe(UW?oawW~V!Tai3B@^C3X+D5cu6_a@CpxNvccq7*qh;L<`f|Y9Y}y4aG1e`6iDy@0"
    "|}TIqaE|e2}YOH&FRXho8wh22evmVNh-"
    "&Nq|&d2X?rtPht!)BueRAMGs)tDnPl%!{iY<<t9SUS$4qy6YEc%GxTA4yq%M=;OMU69J0zh7A!q;}a-iV_6-"
    "e*^0|}TIqaFJUsC{fH*p-#;|I&)PdC!C5<7P3O-"
    "iuUau1WIi;kqr`N5rLAiv0Snij&((X^~%laY+4F#c#l0Jd+V`NvkriY2BRd?WC>J*N4bM8KTgG6jUGpcCaCa6-"
    "xLZgDIwI!(<vB(<OCtvP|Y5np>iOcxOw&>sLE(zpqGI-eEJ@lhn-_w4mr<aNl-XC5zz<7R2Q^Sk22)a7&khyLnj(?(NBW#lfXaQY"
    "V|qh^F)%Bl1v&DD)r&6$pSGY=~in5<bXaifP(0S%;d;mV#L(3r;P=QgD4>>x$bao1_YMUJ<&p7q+KWI~AN8wsYJqJI4)oZtNWQP+"
    "~a4L#cWh9?j|{qxkuT?m(5z@y)u1-R>sCW4cp!B*;S<qR@jBR3HF$upx#OO86jyDW+-"
    "1WSwd<TMA~GEE<+#+GFP97EMZc%<`&TGp<|QVB>K_Qp{K6RB+v{8J}blD@!IwZ}?K(67}eP^HwIY9Z4+eoo>q{_V}0#k4axTA`fM"
    "VLJv|<fdJUSh8R{T;e!mOn5G4jy)-"
    "jfmzu2q({~5PqD3_MGvb!GW}c+}nv?^+v+7jA$i37_xv_!qNH$#4kCGNkJV~Rnc)~<(U4Y3Juf$~T5`!SLowuZw`qQORoFc@a0}0"
    "Rr4l}rr0tp^qAORC&w9}*H2%}3%*K}o-"
    "u5lTkok@135b3#@Bp9;VvBA@<4SabEG7E?8R4_cS4OO(G1K*mg&cnAWy$+EQij7xE;L)gy3w`4)SzDu{Cv|~^B-"
    "9`T4d6o#G`ye!2_9e|0TW}iW1k+ik1PeV(*4g`jxz6XQ%WeVN#&;_TME{Tk_K?xmV%>JP1|=#O^KAYYTEve2BYk2#-"
    "2MZ&HNzUCzzFlSHb*~tSeSGk^wyF%SPm(3{mJo3Mvo)JJ=Az3MG7y!4%W9W3pZ~nJfh}OV?O#h~Qvf))iI&Jsh%A!EnS5a>IG^oe"
    "%eqB@v+c{)H~lj2rRZr0Qjq(*o#2vJ{L~hqOY2`p&;-"
    "zVb>jX|jQg(lsu|*(pO5dXRz&1i%h9#IQmMA7n7aH0_wIPfaFE!K_}kWqGl@om06dk%Qb>OEK?V*34wm%fdsuAP(zRx+Yq(+>O!N"
    "SuzZ$H{CBB5G-IoK;yJale9)daT|a8)fMy2UR{4nuZ|7K>7ESgCvtrdZHfn0RFX7o-pY-9b>pcZn{+ZmTH*OTnP>8}_&F_nFHg-"
    "x>jquw=45>@QO>HQdXrD~y{wD3_@muU`{Uv*etBz)nu2{Vfm=wp-QKm0$^nttToTDTG|EeI)~F=jRne%FB#1^AW$Um!kqnRdl+L5"
    "(<e>~v=s^l95CA*a5W@;3e2~Eu)3orNR+_m0>jquw=46h_Q<AagM9x%hhs<PmHj(;sa;D<athg?Ie<&q4<xFKvN+_-"
    "k%S7sKL+Bq9CG8)QawJ;G$!;&T4(&-7q(Tv5(18T#0f!k}NPz?oFpz)=TU&=V>romW(<OCtx-#nK_-"
    "|$sf9hG*HpzWcZ$_Ob@&~)$#XtGs!LL6nXyiN4Zt{Gz6M-NnIZo!*BrT0Z{tgYwO~bv`7MFU}-"
    "ocD4jNjxC$Il(exm!h?CjHrj(`0vs*S@0#6h`nM0}32KK%jA&jT`*o9b|u2phuTf?CHv=H{j3R+6Hn_f~b~mZMU*xiD&%Hd2ub4V"
    "j_<v8*62^63lMcSi2(2so+`;uEV_ef_poca!j*Rla9Nm#YB!1Cu=?Fw92SM7@ClS5=6icI@ADz3M6=dffU2EVK6<Uk$OE@1`Cg8B"
    "x7aO4ry|>Wr@nuQjfs=fTA@iu{3YzYQdpoARH7&hUFLOMUR@?skkazmWucR`SWrV>Mzb}e#nH=NpENBx(;;+LlbgPf(ZCQhZ<l|f"
    "dmgQkYboN45mjkQm!Y<V8MpPX9q`Pwqd!l^MK&d@(+fCBewdzmRg&4yHZllRx{y~^swzCP5iId4OK~a;E(T#!KNhPfj=UvneZ^Nm"
    "hR2iuWWD#<Gg&FCgh+55%7Z!HNc<(2_9e|#V~CcOb>0Os7<E9j*Dini=17r9-m6I#jzdW+*xgauwn@#!!_$+jh7|KK4_kH-"
    "k26g9oy6#2s?U!Q_#D-"
    "d0Fc}XgpIT;ep)OlX5#j9m3Fr9F!mee$b%?7*rs^0}P}XrVWGXDUQ_4$(+N6CDZ)$rOjcRGd729ns1kXBez3$B^wfNB>-"
    "*1YUcPg^EwGin&GpgIf51>M|N-|nYe;;Ev@meoCv^3SJOZcT9APP;Nb=tT0mih4lambi7DDJj-"
    "J;@&77``nmNJKh*V;+VEM2lK^K)3=|NA{gXS$IMR+70;Wy)wCHGFwX!3e0otI>h(TLozMk7<28co7|qw|D&aeu~;=M*6Z9Y}y4aG"
    "1e`6h`Raf(VwFq7Ccl(Tr4<>B`FZKP<^{=Vg=NPGsHZJ9sa}HEpXM>|56fp61L_WpgD7ZW7Lm0~x0=j)CTBnMP@krf7u*;%B$<mi"
    "k+IOKy~2(pm*uT2JTtP^Z;nnO0XM*}A_X6<qwi<z&=BMtKR>B#qGw4e)3l8b7Xu*HCNn8uVO7isoc}ECFi>cNi^kqb}8o`&f1@HF"
    ">Zn8@PiF`&h0QByLoaRNmPJE?gYaD_yDR5iPz*x6W^A^6O2R7>fs*wj>?sk)9cyJd_~{JxD<X0$>LlVpySs4>Fiynl>z^fgW8_HY"
    "c-xPgtObHz9S7a+0=p-qteS&bg%RoiLMCtX8CVUX^I7T`8Wc-hIU#-"
    "7VZmFBw~vUNSCuMg36?e;a>E1$v~*PC0ofLlk<Df(it{4mQNFLJ1#aFvT?Om`r!%Qa2~dWd4i|$^OET4aqA{5>;Rq9R9(Wt!54^w"
    "$y*MAvqYbdW?<dVexg5{X(!JlV@-&$0WgxB&iG@CS)~pFUf(z{8lpRqcfdi-pNB5qR@jBR3HF$upx#OO86jyDW+-"
    "1WV$Dpx;a@U3&$)2LO5nYrs0(B7{Y1GR~{~y+jF>6k}aN91&DHaDcWc?bfa-`oQPH>1448-"
    "EjxzdgqEmYkX}|!#uIe*r%tm_gcx)n0eZk;1{YEw!2=8=U}B7R%%eMSshiW4Q8y<X5>NEmJ2T0xd5lFl3nOjRr4~!x!bm;0ET?L?"
    "xgYs?NlM}KEx7)>wxI>y#1lQdmz&)vC$Tw=`a&|^BVDKgNvJ^x8o-"
    "AfXm~*d5<I{_0w%_2$3D8@mby7z8R`DLt91$awe5nxFk$P8d$}JRvm>o=dtNHMTg_8{LSnRCcr+zXPGl)}IU=^2lsGDXO-pR%S5w"
    "7c(r%Yd1pJ^w4KS==LI@mO5WxaP+<rTz=xNCmf81El%d%;AIaSf6Kb@||soHI68Cq`!sar}Zf0OyW>>f*CknQ)wBdMo6D-"
    "}Ilen2N_e@~)UZMgM^Wxu~+1+c@4Y%l#i^?zTIP{`;&>MTWvhnhZ5V!6D{a;gYR`b%>1P=+Y<AO#f&fE{dzVTBSt$Y6?T+A*2#Go"
    "@}$rpYcOsy`=rMXx1P(q)Gy0?uN@eK)K*lS%lUU$L6y{)%O6@^2(brT?N){Y7yt3`=rE6IN&CnqgZqZ-"
    ">{9sUj?ClR0@PLlk<Df(it{4mQNFLJ1#aFvT?Om`pdlQa2~dWKqsaV?{Yh9lUIA^3jVW>Wwb!5U24X#Q>$$k+*wbyS>v>iI^OdMU"
    "BfYPcM6rjEDZqnyf?hy3QNZUN$$Fs>qVgM&{(93{mJo3Mvo)JJ=Az3MG7y!4%W9V=~>KOWmBzUUn|tpu@Hf^+(q2Ahc=)==^Id(&"
    "E=GPf#$qExu6;who;%Z&1IUmks)fUgnL8JDaD)!^0JEJ@h7yQ*~L=9m^>~3_6eiJ>W2d3n`G`0R|E<F-"
    "9Ba`4Gh*b#uD1>gG(?Zmv-)TQAC6cwP7=$<p`4U2X8ndeKA8deO<TxT|Rp>yA{P3NPg-"
    "G^k45oam||TLUdL93EdLBNw_eHsD8YLUGq`d2;=@4&(442O3^bfdmgQkbsFXemL!Te|E@%)XnMY$;whG<xgcB=Pj0{#?iji&5=oJ"
    "+?-"
    "ha1v|F(&+KZ|f3Vau{*&H?7c|G~#+lga<U;Qej&<k#BDTuak|7Hn9cd2*x7T*c5QQG3paKD~gAFmPP{IcpOfgM6T}pS}Qa2~dWMN"
    "Ul`d6xQS0^Pm$5x~k!H#vWogtf~UL^&?yd=L~o|ocoIq6>KQiLU#mF^Xu3?*%mPO$|y$j|}`BY2Pj1rI1d(0tr*JFmT~rPt1hLQa"
    "a-1si*s)cZ2&<e!nZ%Ke-"
    "l#y@GprRal0z7*~0$}EkwBBinR#NEZ5qWmk1{R<Xu?FjpD*=ESvxy_J6whj$fZL1mOOR}ihm&9$sg`@)u=HxsyIFSl4!P%5_@tMJ"
    "-bAD$=J}~El=9D1{JxD<X0$>LlVpySs4>Fiyns!X4TT&_7lV!3fC&|(eYz7UEE%8k_Dpyn|7N8!i<s>TUOs?avrShDlflzNye?)J"
    "07bUdT-w+>t|3-Fu;gTeK4Y!hMxW5g{>2;_}mhO}x3Oz_c1p;6P8)8_Ygby;9Vw!eLrW<rA+LJjdA6kOZsAR<gqpJDnM+cKOk-"
    "9}2o__n*%SOdVziL~DaLNM7!fQEvYdlK0rdKNKI<zY1q4QFJ&bvrPy>#|wl=^koIZg~ZkN`d4FoO#zkl+CZ5-"
    ">4FJLb{NxD@T_$|&07IafvZULMUP-gDl1(d(>a{IWC;Ud{3#dT+7;AG)@Qa#ZRl`ODjy@k_!c{F)|H8J?DbZ}wRuU7nL3{TbJ#P7"
    "-Pmf(Gy*2O3^bfdmgQkbsFX+Od!Byruk2S5^_0y!m8?gXaGpmh4hKT(c1`Jg(b$=*g-"
    "$Q<ubJ%r51lk!72t<|IHp+LXLf(aoN8pQ_|4^2g*lA)o*xY4wu@mb%ma@5n<LqR@jBR3HF$upx#OO86jyDW+-1WV-"
    "W~x;a@U^RFv5NllDNhF+_Q6^&ahf@tX``J(#LS7q*@Jda25l=uN{X#3#X-&`9-IrpSy*Q%|PcV%mHU^x#$DyO+mYFvvTFRaLsX-"
    ">1pZAq3FpU;qu)os#QzdK!D(jh_z7);;*0s@WGEDgp@{cuQBf3`!u6z$3UUJh)AY}AV4cO&`rHx}hsKyD0YWrn=B>#1nWa$EVkav"
    "oZf^H6W?SZ2r_EvI`b*HgjmsdRBy{E_wjWU>NGZ%5i5P9Dk-g&w4!0s*jt4Kb`x!Uq{lF-;35J8Nb#-D*nFo-"
    "C6^E(p(!jrX^y0v_pdjP3{VfBVBdbs#ffqB$YuvCpJDw)x?B`Bh1gD|7j9Q7VsGoW3_D4yv2G^6{KYXZ9XtF87}2v=+1YJ9;ltfX"
    "{o~NLJJ6Ojl5I%UmY_cCaA^7ETa>0}CKffQXxK!4%~trufjm`#*iRe;3T}#vhS{C8M&>oRAgpwneG>SGH*hwk@kxuy5mSa3~>c4;"
    "sQYEKc9yVL{I&_T?n@X;819XOhJ`(sNOPGRy9A$;m(g@Nk0+Eub($2Ny)J#1w59M|-"
    "jq3+l=!78DgMXI3<LCRNgGz>QwV%^){&XE?QJ6X1;1Z}R8vY`}eyn%Keepw@5F2{12(?V<^BN%fy){p-"
    "zKCrgH;##<C21|3L%9&nh!g%n2U;DQL2n4%5q=-HCg3hK%#C-U|r-"
    "rSauF05I+L|8vFOAT8}3$J9=DZDM&sq7w!%bFGG^_~|r?W2?+44x&_Hkg$on($icDu*wUg(TWqNtP2y7n*nK5QZk?pac={gAO&op"
    "aKaVU?9aXZ5T|?)TE+LmcfF88LaVYxzBu;q0)_YZ&utXn6)d8XyqkY&?6NS#PfMHPvwC;D}GEHVtZN=i;u~;lzyJHuWIv73R`M!n"
    "|(>2>|JT1l(%UOn^G68HSwzR9}`}6{h!ibm7@X(7BB#yX&R+D8j73v;XvVm%xD0q6_oj{EZMp@oY;_kk_^K+yAF$rmI@#m8<S#{d"
    "p0j_TJ{ES<XAfQzL;TEbH(r7$}vPv%;4pwwF39D48!Hqgc<tMU#e4wFf<_tC5V6@bf^Ia6-"
    "e*^11W}S!(e(=B(;JvN8=$05U5x%ls7BIowg)B=+>g#UrO5XbMr>^Ztl%s_mUx{@T#Y;bLyLQroLHv`nshK#M_eG-"
    "``2BH3zyg61uw311Ahk$UzAr;0GOQfI$TkJitJTVcIa59v(@ppv)e&V#yQy2k`-Tx{y?Pb|V(#ZRHubg!vrw%~%gxShSVr-h-"
    "_?&m<B*IGdH}^K4q(hv#Kyd3U9SDwB82pV9@>QG^(DAOU*7VFnjcAi)C+Bw%8UHmsxPL{coME2CIYIAxjp!?`0#*Sc$a{ljsok71"
    "=l!z;@T8a__gabB)y$9cI4IeVF0Qg^j`&5fYZP=}YY7g&%0P_H<aG*8<94@sy&2pYhL9B6n!1rj{KKmsPlXu~`o;w7Y9P*+yDpz5"
    "5Y9vQXaZc|c^T-"
    "w&!FCR#u%5@1PT({n{F7Z$&dv;D%lx;#dIjE6qGa9+3Y2t4r#3gb`DX`UOy@hxQCl6(aLJv|<fdJUSh8R{T;e!mOn5G?*=~i0`24"
    "$M;O|r$j-PnM4Z^hAq;U^pL)^;R>&C<CB7ZzXbUrd|Hs^+H_9-qk!wON!I>S#+Zo5aH=IM(85yK-"
    "9YU5%uwWTdZjojjBw3Oz_c1p;6P8)8_Ygby;9Vw!eLrW<gn7?fqQ$jzc|M68}j+BGXc7?q>|VQ$?P6-"
    "%<kyOOkP#Ua^@TZ%mYTFa+hEo(2!>xeiby=+Q1<15n3qRLpRa7H@Oq?3m-"
    "M4<;Ms6YVhU_%Tml<+|YQ%uvs>E~fHlj*KpDh6ftvOT-thzd4|d1W(M<4KBqy6SJFU9+?k;i>JPg8ZT+__2z2(O6Y|uI2tP+P~Fe"
    "4B~Sg%xTVXE~p5%+)UNaNDquo9?B4f9;BcG0kDG&F|1I+2N_H;O$)tjq?yTdUoI7cvP>4fSkmNZ#Z2a3t);3{q%XYPkNI8vlXj?k"
    "TB0U@-l!ykdzDM*N&ATEN4A+5El6CrRqPH6vNjEuo@Dp;QrGejk_w~obfde!y;MbrjKgX-lR8is!GjDacp!m+)@e6xv4yu>ZT6OR"
    "A1>vJy0Xd@?H42spPkc08+J$8czKbqi4m#OJ7(+9<FQl?hV<q9KI@F%+o1`b&VzYo{J0;!fg8w<NND~B+<;TxO4TJupL*A~+T!VN"
    "iO21w_T`o?&_U0;IFM8PDNPSLsukwTSF*Htx=m&EPX|1^CTWajXn;ra(D-pJe3@g--h=Ltq)<~=RtcH9C5!aOUToBwUbf}jP|?-"
    "~*Ndr~`04X8_fVe4qj*aEfHt&!Z~$+v&4oogNnqiNrJ`><NksLAB^&YZo#9I9NS2!}#*c~cc1(_^i<&TNP%=S=<$5X=ed<kt2pwQ"
    "BfddE#G)}WL7&q0%eDT3)TdG85eJ|mg6+;R4tq5DVoXX<fmAW_K$NVn-Nek5D&8RzDq9%Y_($S2J$R6@cGSu4LpTG8COQjntukGK"
    "y$*3`TFDEdYvQ+Yp$}(!y?&J$0FN#~;?w=-ocQekK9Xiwi!wM#Zz<~u2C_vDB+;9tTexli%*M+Q<sLJ|Y8g)y@<-"
    "LgKMb+}B`Qy`)snUEC{WXb^St&}wyHQ(%6vY#!@GNVPSLwe|NrFwi+?Zxe7Y|_1xr6>u{iBq$PPz~r@=%5-"
    "^dJQl2!I`Ih+%~iKFDB-"
    "Y1%QFE@Y)dRhG&8J;|U}k`h(bnjN5BKS&abYukI=Sny!9bS&ZZmXIr4t4p0l@plL|4&*X@^2kiqc$K&eZ+K7l9&%~mSI3eb!0AJ1"
    "<e>~v=s^l95CA*a5W@;3e2~Eu)3jqUUByd@s!Wq@SlMk~Lb`(`Gg)vxE3^2VWPrMt3{ZoT^7%yKJ=bgud=>wPpdy9ff=9V-"
    "564gB%=17FWuoW(qz7>N6dFZ{K?f3`2OMT_Aq5gVz(4{f#%RYpvi$Fs5>?$<C8~yMW|DIY!40-"
    "7(`RsQRl~x9g~|kHR^7utIkbh#lN8o2$e~Lxr{xsq^aiw~CK=vV4~S9m0A5OZ0C%R3p^=0dgrEU@$bp6zR3O0v3?yJ;j21QnC(Z2"
    "Br}nXhVs}<0mhyt6Q??@LjaR#M3!IZ2O9=Du3eGHTPc(1Wq|uG|KrB7WZS|5&QY*VMNiDzXh^LiUD!V%3jmXAhB01u9r6b&thcZN"
    "=2PvpP0PJ8x3@eoIK?YMy(@vM_SCiR_F3V)zghdv4k7Zj|Oo~V6{FIq&tu9H+-"
    "|Xh#N)E_|D|QU+lK;C&YT``0m)^TQ$(d$Y(S#!lQc^p-K9cTrk&G<r&WLb#@=%5-^dJQl2!I`Ih+%~iKFDB-"
    "Y1%Q_fSSyff|<Q+s4VLWi!6#ZrKI+bB_;4j%^AU8I+BFcwyp@=N9jzqGif8@Tv2=3dGd`9^rziN-BjVgU;+mcAZVYaX_W@!rrLO&"
    ">L>o4*U3S}sMKBc#w3G^H@Pq4#l9q5^qz;3?%f$t;O@aZl85n__yH{loNgwtLj~G8G_#A>UTslRuo}|-uq9LT<)+CWIkE3$-"
    "i|N*i&>jNZ*1!j%v%giuq@SLf^D5a4;E$X|4`M9ot%M(1qsRww@;G(%3bNV?Bt;gQRqPmDi8oW*bu`CC47*<6w~~$$$r1ZO}RvOO"
    "MR>?lZD6Tn-*T%X;PGzGtV_E(H`ws5)1#(s?Y_Ok9Oi*kX*iQ%%fDQ7Wi4$<jWUovPr4S8LSS=3Eo>GGgr^2j&y=-"
    "7d3NDdO>%j>J$JEH^|Te3L|uIK?F-o(T;VrLrHn8?u_zS(W{*AZCF~7z(v%#(PH$;mNxTdk?6$2IlY>datzD1GYBWHWY8@v%9-"
    "k`R!Xgx^df0nBXG-dI+A-"
    "$n5Qot&FK^&1|3L%9&nh!g%n2U;DQL2n4%r?bgFq|6`E1h!{0ivCC!0c(;lx#X=rm|50>7<am6y1H{9tfraHDw+@VF@`j=WL^;P1"
    "~0_U+z=b`qkTheT4<n7U%jCWU02~XVg4HxPVh9=~o1QGCq4mH4_0tp^qAjL30yl)VTb*aT<5t>zLNv{0-"
    "3CYm9V7IivfgNszRXf~@My(8SRK2!s_w=fDt`$i{cqxleZ$<-eYo~I-"
    "Ha{xfdUvbRxpHc;>w|<Na7X$c$*DsanvjDMM8FR^)BuADBzS;<6vMRB$GX*GvS`Y%Sa@UQ9HLDb4(BBI-"
    "OPRB-K6i>cn*)?*YOYA(b3bA4vMvmN%kkJxa)0fiWj~e;CM$;7XCuhE0+&7#;B+<Mw&P_CrR-AVJQpm&n2Sn`_uP&&;kl0c#r`F4"
    "j>@VIL*clw(yqcn!RN`w~@+NnIrPNjmZ9z<>d13&h2ZdSY&W;x-"
    "XT~<O03CZ2fygPD0OCC9qz@if;DhB=k<M7NSM5O0*<lMGe+NTx=v(paUK0gHWdqVQ4}QN)Q1*=uiU;Dv;m-"
    "22u>uj>YsOM+#$QTI|ef>V}ndNeycSTEn?xad@``>)vJF_6&RGjvH+sN-BhB*<(uFLF08o`qA)(#vMr9k@r-Rezcl6ycx)-"
    "&*}uB1sNy+9&V7K1r$c;;DQL2n4%r)=%J02nCi}`ixuooNOZjvrrsU0IdZ>jTY?9Po_v*R5yNw~s=2l#X^j_g#|?({0_a?m^;XKd"
    "SALPb@{;-sZr>!`al11v^(S0Mar*=(1P$Or4m7-=0tp^qAORC&v|}GVp^@rT-C31A%Da-"
    "#&c?f7(3}Chy>q!nu*x36jk)6nw<}UsPU^GH4_WWYuO}U7(>0_4f&~l+Xq<LwlGbP_Zlj%7r>@N3d3S##LlO7y2A95^yWeT(y_Cl"
    "Do_5rUB>BB{^k-"
    "xhTXNyL?$as}dgKBs+|%Ocw4i#iscPL)N_niTFUETvu`g!B3R*NC_pNu&)@;0;w=X7ITCp$Y$_ipfo0f{(E56veWk*sV221m@XW2"
    "f`-YqU>!MfZPhO?63DL7B&hV9HqoaN-"
    "93{mJo3Mvo)JJ=Az3MG7y!4%W9Wi#DpN`<UUo8|4Y(AyohUOsHaBZCVYk%I@DBg406aSOC_wJ1Mk8Smfhe%GstTcCG%q(=hk4!nM"
    "rbQ;abw&l1%h89p5!GjDact8Py=HrIjdhcB=y?6W_>ud5cR>WyGswR_jcBKp9@N<3`|D*--"
    "m8RsnYmyROnP1FmQJlo)Y#n@dBo&2EY!2VC`?2uVYODuG1>2oeH>{U$&)CUCX--ZiDw;8zGg{a5g*b5p&ef3@J0X`XUT!Dpe4DP("
    "g*=oY3Oz_c1p;6P8)8_Ygby;9Vw$#WraMHb(v@YiM*Y!x`Dn>blcprQ=B9-"
    "SdwVuAd*^Gm?z)kD!Z%X>^Y%zWKj$@)@JehpCL^=&l4}1Ef%~K@;cC*aHC?6)MTkKM5}*ehW^f?|5<I{_0w%_2%RaidltNwI8HKw"
    "18|g<kwmS)m5<9bLo;AVaiH*F)b=gl^xKlVO&QLR_vY%X)6TWa)*23YT6j2JVM#N2{u&)EubjtBK?Y`?Ip#~vn03ULo;RO{)@Bjk"
    "|m>8oi1L;;$s!(-jR2hjVh3YQzEzl{tJCzWO3G?56wnT_tVNBA#%v%Rq8?g?we`p=(QF1tWbv-"
    "$+Yaz*s<WTpQZ?yxh$mV}zGU;pGoxbmM@=%5-^dJQl2!I`Ih+%~iKFDB-"
    "Y1*=xZZM@}R+i2DooO5NTp3ebc4hltu<d_XmZi<9<$(!ZOc1Gh>K6MsZ1+#m;<eapQff&?n{puQjY?f?uQ;cU9ILw7JWTpkr%z;&"
    "hcZN=2PvpP0PJ8x3@eoIK?YMy)0WM2(<wExGHo_(9>xCZtt>|mY*3Um(7}-"
    "%5JW?ko6D=3hp2yT1zY{|vZPm%oWkDIsOBh`m43FWxw-0kKrpl=TZon97NV~&b<K-"
    "BlpzW|NI?YxU<VswSfPXuGMHkTc5J4e_1#i5E7N9EN9M}0b7*6ui~4qllg}@<xY(#lY>QQ#^cN4zX6wslvkR*@>CH&dEdM|@*`BL"
    "U$V67w<LY(kXVLkwj*V|gul%0$v4fL`GDM*VDX2gI>|jF-tM^A0MR%6%$Y6?TTCmxAQ=92lU8-"
    "hf&SzIPHu_tZH>UAyTlGfW3Y~cq6+4I<5u2@^NI$bHhOlns1RHPaG4&+r)}v>M25USHiOotM91?TMaDw!L5JiYV2NIwM9A<DK1rj"
    "{KKmsPl_~BAOY9HN}OWCaMjIvq&>xq=jnn}tZNPng72l0Q~);HAE5+jkiH|B1$Y9Xi5nN?Nu9_%P5IJbjZ@A_1(pvt;9m8xpKtM*"
    "Eto)M>};81JE3|3_B++RxNKu^2dICQ81h80W*fddO5P=KKMxZxIF{YKMQuX}JQ71f<lY$UjrI)#^0HchT>rV^E>R_6Se-"
    "^D*^3%jQ!Z1=^uDxYpd*|qv7!Qhr13k+}A7qhWqtF6@oTW#HK$t<v2m093OMilRGF_i;6eX;GBz<~q^+NWt+r9E1T+i2nSZ8m*<y"
    ")C^yR*Yp0cA#dO`|77^sYKeTh%0{1596P-K)%(KT(?hBH7x6U^%uu&iLfH6r|J*3L>Q3_fH#)<-"
    "#a*#k7LcIo0pQ5bsw`cqa96*b6=N};RjiYM{C=1clw;pbDh2-"
    "bt2#g9cqAK1rtKx;DQJiDB||pvPFMOwqQD)dXy#5;Z`bZbXvLlMf~5kK)KzNQa1upv@Gk330(j;0n>Ju;GJ!lzvqRdQW`bq!C>WD"
    "lJtr<P0q?Gh0{`bU{E%1{;K#uL@%=84pt;*y1yn16t619bEDl-D!p_%agURSGDM*VDX2gI>|jF-E0pj-"
    "22)Jaj?F$eAxqV=ESq_ka${IAf12RxO=86?a>8?-"
    "GVVJp+{=xj6`G6YbJoj8^Qm;y=~xs8LHjgKt29VkG(!vV!&`V!`%Pa|M@uitt%#pC)agbdN4?!u`QR$gavYbtmtD-zxF+`9OJ#*l"
    "SBi8^(iqLq0FUOO@#9)}5xY%a#D`^W|EKS+V>Y&}myb&?uRV#E<DebU%%9p3&Ebt5(L7sPglKJEs!3X<*l=E4grljMR1)cQ@-"
    "s&V7);<m0tD^TG_BHL+|&=}G5G!3HSKZT{B^Qm9+cuXKFeY^UR`T(o2BVwD(Lk2t$P#?;pg!Wf4q})Wcnvd!M5&<f^DI5)pg5+*G"
    "DNXYC$25+LSF529M?R$D+5r35oANw+vw3Q%&Rh<;2b}OXg;OLh|SN>M`zbXt3$iK{AbVI<1RSgcx)n0eZk;1{YEop@Rz|SYnEH%%"
    "eS5>a}%el$r7GEy;G^D(1K`YxF^G0VVP5-lUY>p0l2NyeRj^b|4-"
    "VES*eLlsd4{iX>|b*EN)TcP^Q%IelpAuptH(P7t933?^_Ofq~ZJcH4RDT`j$JZjGNSTHba^N>@LQ|IGx*{F>jzzi5H`uo<`RSEXi"
    "I*4GjqOOf{1x<q?PCewoDmG+(_`Ov;pnLdBAj{W>-<NSnGRq-bz@ZVS8Xn#c}SATCrIyP}Vu4CUy30nU->HnLN$-"
    "=2a7@ClS5=6icI@ADz3M6=dffU2EV=>*TOR=^riv{Ib>)*47Qu)hLnFenoHZ!}DuC9Mi4O{=78MgKJzWMTmrxLOJI3oSq)ld5)ab"
    "`_+Y`bc)(wkUpM0|Pt)9Yl;=5(@Prw(CgLJmq00YB(a0}LvV-~k3w4AYLq^mIUKwPlXT*W#CPCs!x+QL|Y6)sE~Qa>=C1>H7-"
    "zOdiLRcu4&FcBJ*SB+YH;-t0s%Tz|F?YDb2EHOcNdex-$#Ugd*Yk*X`ca})d{H}004C{9W-)~IxxOlF*3Dmp^o-"
    "~tI6I3S>HTBW_Xr50Z4QL|U7rvOqWF6(P)JY7k>RV$L=-"
    "PwrjpW4dXuUkB2xL_CB;o_O}?}Ma|Y=+~8YnV1^j+SVI=kw_JsqMU!ftFs1TOU@$jb&2YhrKHql>9ZRWbSWEP*gBkmPPh-"
    "F_pkKeGu(hq%oSI0Upgm<Hxn|8jhPTy>%ZUMe4dUiqr)Q+qU-Jv0#{RXUmT0hDN25z_uiMk!Z~~TYCrN=I$GuNRr8LYFys!_@-"
    "9p6z5HEMAzPTd7YwH|919WB%uZ&XaFB_py34-"
    "Nbmpy378n8Ed%N1NUGFzXOy@JCT%?x%q`hi@9I{#kMY`K&7x(yCJ&@aUG!%A=Ej?4hWAV7ww_ujX);H-"
    "o@qQwk;lgKxw<w;NwLPGT$6j>Uish5yNf)OAqqW6K?MR}2ODBop@a`Im|~i?Y^FOVDdm=BGw<Tu=I42{nZKQv<nXU@qPbx<TPoP;"
    "*t(6l!J)+m1~+y=5)NNzf%s`nyeq-C(a?m(4@qjWXj4;>kF2B;@1}OQ$U_;T(1R3IAOLo-"
    "A%+!7_#lHRrfJJ&y5Evgahd(>VajI7oJ8S{FPhEP7i3LUm4yBl^A$|qNXcS}AbPcu8PW2NELyG>^qPDll|?tTvjr7O0AT|QB4FSE"
    "f!1j^Zn3R*+}+YUW|*Ja)QAYp*nKY>+~D>il{z<lx9Oh6Q}})S%NEp}G*zSfCaD9L^~FS6>#5AO>5@@f>+J#cwglt`>6cweVRUca"
    "9d4R)+wJm$ZMU6EtlMti+gjVt$xt&c$uf4Oa7b94k<YfGp^D27GSsZ-"
    "S@x==Fp8cR{<do=l2C&XG=L8|(C~r^BzS;<1Wb(4f`Lw(8b~)cQm!uZi>cWexWBwF{`9wYHd2wK3?q_5zi356!X5Fae;Ky9JTFyV"
    "%99%Dzaw{}B`u47DZbgkgSeK4`HNKM-t_0~6d?v3NPr%2n8Ae<Nbmpy378n8E&J$BNh;QLXH={UXDs$D%I(;F_2_9T&2Rdi&;6L+"
    "#Xo5ad!Qw3_nAx;#3RRYXZj~nTc$89`MV3Ye0Y%ML$rD=_fsPuGMnaQ;C>Nzaqo3d3llG-vIM8A0XbYqfrJk<sNjJF23n`xxWyLU"
    "^I6k#aNR3O$-M5qtOS{om}q}i!orVjiSTNk;lZ%@y;NVN1cq#+b8=9YH!tIGP4-Puaa`-IOOdANS?VbS`-"
    "7U8NRBq6(d$%B;`9lSlZP@yp$93bKmhDuLkugF@IeMsOw*Rlbo(TQ<g#oQp3JB66Az@XYv$Vn>TC&!wWVEldDC`Y7arLSihm|m9d"
    "4vF(V(O%E>79FzrJZ}%LnmrXgq6d>a(OriY_PR!ud!NoQDgt;ST2xQ>lv6CmT)@Y7l}3@F52pUQmGq4=|8`i7{F*&_z=N=|(_m=V"
    "kWt-JJFEr#IVhZ!eg!O34E3E<x7E{^TCSGx&M@%O6+LnR!JlMX<UvieP!KqY{^EXMK&wxnvHQbZDIWEkBEYk%s=)KmYwd{+B=hQ~"
    "V!%`{#fD=YQeW_gzNgG1p8+M@up|Q?Sm^c)UuW4`f72yL6Y|{?pc&J3lfXHe>E=iP@!Mdc3#8md8XstNz};G_zaZKEAfd-"
    "1U+9z8P~@OUy2O_tC<48&3rpM4lw%y79D_JR$E&t8p&X?jig<{$Xp{x<6{GH`CVLT36u6s*pObPJcPy{-"
    "f3qdp;mOEj2^zX$_J4UP%!WUY*E&?{l(%)u;5Til6ht_$RGN>HQ$(xztRG?n9-zTX$APoXT|Sls3Iwu1vQ&rgVLH-"
    "C<?48Dn2dj0}!r5(zPGgX8nMMD`^QV>;8v5Il%y@bgCIp-PsxzK^fJskHu<r17~}F80RrwhctjmXV|JY~E6h<h^%CSI0p5^V)R6w"
    "%wmg_vgm_xo=Tz|3|f(&D0LGW=J<Yy~yIY@giO#jTfn0)p(H$o5o8)y4TA>3qkm<6`s$Nc_vSbpVQiF82I=ao}12+A7*=5S7vm&#"
    ">={uhkmg&X5+=YXd5q<y}$8lao>&FvVAeH7Wdt#nNxnFW(gk~HO+uj8`AtIQvR~>CSGZcw+YQzC1=i!+Dr1ZuQxrXIC&^T6nc<?3"
    "IxCoHpH+(2_IxI#WX+JiXRp`viQuhV$A~V8ZJ{euX4()SQEFnH@od=yovYBp!r%gTviNc#rlR>u|6(V)ZpVrT@v~?>Jp68sOxP{e"
    "NwDgPZomd=}I5xIe92U6nc<?3IxCoHpH+(2_IxI#WX+JiXWDLauAzk#rmGyB`n*1FL!9?d{Tbf%h?jw%k7yJb0xFl>#A7s-"
    "Y&0m5+LK{G}B7%RIT`?R=kh{oZOV=%}9o}_I}DJe&X&#oiaqB2PvpP0PJ8x3@eoIK?YMy^OLRkVL{yg>3df6^5$jZ<%jIJ$E6K%R"
    "?N?t74zoz=;fuvbKbH5dU^9$_VN-Kmwyy17II?6!m=F06|_igK~8JELh^*CH(j*`MTkKM5}*ehW^f?|5<I{_0w%`z$rjUPz7%)s&"
    "MLQ8w5&#6aYXzLEqu`{+F_|zlo3;MYk0*y$wXzjSiPd$+j+%vv64%Aft8Ay_iIp`8N5L`Tk!^ydy>9%o;f6;1|etwA9A4K1r<o}0"
    "0Rk_7~?0KOt(E!tF1e$4&C6qb+SQAjp7YjM7ihkzwrho+s5FtOn47wzQI>B-"
    "(Yfa(VxDg1A_KxnpSC$wrGYH;)nm_SJ&Ipt0R`FE?;9w$BdF@JuFFPV6QZ*r8l?b&h_Lm`Jytazqlr8jAm$nNAuA5aV>7|KIyyhN"
    "|R0Bjc)Ix@LT3*RkC%Imvrju7{~~ibU*Mi-SRTAJ3eCXHO2042^(8kf?2PeOP(>NvupE%_`hutyYnOVNmJ~Bmaw^0mN9ijvJ#gqo"
    "r+hs3n;HVVPk4}N&}?iQrRmf4_Q0X`%;>wRT`u%nxO@r9Y3|zbB7PFs$6J#F!-"
    "sZS4DR$OO%OM)&f6eNxbBhw_6BkcF*D|{679=ivqhp3Y>2$P<Jp=_%E~Pm8IvEk5i$_=}*}GApUQE3U*iKS$T76ta2h9PgV=AFe@"
    "gxmM>efqm}RE%dXj%JtW?A-"
    "q5go*+U60tL}8UI*5RQ0|Z*9VcMiQ8j71}@pblme4QuFUT13`0blu$IQoQ3n*C@<)AS7`@;~;Z(^c~*9>UM#AGZ3nd>E+1rLkuEb"
    "b}|Q5;H&Yq00n!hQIH(|E5L64`;Bk-X?@yEfMmGiKF+>TQXiKU76ke_wj$)B6QzJ=(}dn-"
    "7P`m`(j?`UPV#|RV<gJSFyrfUgf}gUd8<Dyo$tsdX*dLc@<r!4^L=yNx3}thUN0y8&3GKW;lO94m7-"
    "=LJ1&jP{9KU4747%+oCN#oU3}3Tr*pISeW;J`tBz_Z0CvIusJ(;!{+SZ4O@9#&t<gcjonBZyt>(IxMubmu{;jm$gJ3FWLh(-"
    "Ux~d&D(WOYCD$cyhsi*o^cU^~p#>Qz03L3Tp#>C1=-`3~mYAZ|9{*v{8@{bHvzY7$dZgN9Pe!%L@a-"
    "TO<&zFfeLMK+h<z;~VnNHH=#5Aa;D`hPj!5$NYF-k@TB>2sl_4S3@Vb0FRdICls{7*buyZCKPjypMI!N_yuX>lf-"
    "%KYYb}A46JJ=8d3nz%cfdvpKK*Y_r+UGwkgQA^{X7=e<``DJUC#&>YHMt4Qs!UyNd29D!+ly~`7UDolh#2+B#-"
    "dTlX**gm$E#VZsp^eNO3u+q`<zB6l2ZH9YY*2L?a%~I=fONPeq4+01|Rpk)u*QGtxqkz74l`wC9hmF@@0&+y7lS&xVasjYs%Qs5~"
    "J&=qs!7!N42AlYTb;{E9t1C$=vuEHG_FDkK|!ICVoJRnm_K0zdf^==FZl>R_dxr1|DxLncc24W8LU}5&yR>f`8nnjy^U8?^1Bvr)"
    "G`>V`T{%EQuqLc|mz&!#0ACSz#h?DCu+8m9gM-"
    "4e)Fp%M*E6{G1kF!N)D(Sib2i=x*s1xY1%P>EGYol_6ujRmP9|tg+Rmj6E$ex>0OQstu1>B$v0lD1B}0Mf%#<L-"
    "L+3UH*{A@<blSW8w$2sQBZ)X6&e`;@*}NGd_$LWPBKx`cxhfh3+F9-"
    "%sjH*Ae7dJcZxKzid(9$34(^p{c+RYb4t{XZE~txjY;{mq4V;<PA?(dTw?<=6CT=ezubSmXu(ed&w$VG+*e;q<>If#wx@8nBT=eX"
    ";I0?z0ml5QzZi}DRIG*D@&4P#tIntE3XzEGjyKH3Y=O{@F1SS&*NXVy6OHfNkz*|7Z07ET2jXVF`-"
    "vk6NfSxPw1+dbQ|O()T^w?TJrKB<3!7~!t;4D&*W+Gb6RwO{J4sm*lGGAKCDpe{2{aJO_}Sj=W1`ew=j8TlisAoZF-aEHt9`TRx@"
    "w%$Uc|JH5;L)B)##p2Axmci2<f1=-"
    "ivy5CcqIi2<e_G$~|qa2V)FpR_u8C_@x_kb(*Xzz#OVutEtRWH7}vKiiBS7G3?HzH7#5$p%05BJTD%GvkzuP1A#B#%T-"
    "X^rp*Z#+e~A<Mg(eQ7`VN_tcD<4Sq&k(YzVS?Bh)*6TlB->_eO)#GnHS&;t%LxR3$~9$+8=6Jz{rlj(9(N)-"
    "2GlqmM5CE|9bU}l=$6*IkwnJk>fn^_by$<6(Y)V`e6-"
    "ZnccW}2y~nKZI}=1j~q^DMn>X1j%}IVTA<2tfn*kOK`bs6c`T7)Zdx7(d%)x;~b=#XVV7aA&RPxA*_G_FieR>s-"
    "`sUrr0i6pcAeInP7Ragm|OMXVx+0*Zpp{5bUDY=3(HJ%=rOZD06mtqUx@Lql>&vNY%BsQI^PH|Ksg7tOy7d0TE;WP;yKJLUAdDd%"
    "H0Ws_$^huMbi=x!c}f9^^;{%vW-wLkab-"
    "`0Hg<66!H#K}V$qR@jBR3HF$upx#OO86jyDWR#_MqNTkGUHquw~oX{d0TE;D9_(53)uU+b!axaxQE#IWj1b2n2lQ!X~pH|!^SO5L"
    "A$NToVN9t)Ao_rxGlF0f4A#d8*`@kP9Dk-g&w4!0s*jt4Kb`x!Uq{l2~E{D>bgiW1LxYfZ4p_2w`IS6M-"
    "I|#+xg$$oh`F*``c{X?wXA|cK-Kw`@?M9m6M~tyQ^}yc;-"
    "lK+<6fjcjO}YFF90P?K|(;uf%@fHRPcTQRqPmDi8oW*bu`CC47*<l+aXdqptoW^>D6@yG^rkw;?uKFt*>_mf5%~M@L<}6lde!sM)"
    "wD*@yP*s^IUQes<Z@M7De9V&k6vDDJ6^dzv<Ne>@vlJLe;elZP@yp$93bKmhDuLkugF@IeMsLQ}Pky7ZNN#JM)^*;V1+{V}s~U(S"
    "y1kD879vvPuF*=*cjGaL7_foxs2mUIKVim8+8sEJA_pQ4jet8S=~QVr$$<G%dJ@9SsV{SWDn^-"
    "<}M`;raox2~UU>vP$7+&OO&S0j~C4HZx{g(k(7Y?}0b`Tlm{7kpioOV;GUoUF;e^;zpT^#$uU^(E^!^>ynvbvb!em*ivHvUI6ue="
    "-L~{2gdlF?CWMHBkxWQ*=^l)eY5Ks-axJsb5IHskgP?yi30!m>Z3#*_{qX<vn(=k_|mRl+#3RuI?(M8Y-"
    "Y@3QdYD**5795cR?jdKz|nP|_0*=B4mFkmFcKGD$z2wGMS)vEF_Ueyl?sT5!+bLyINx>#lFR4s~c3$$k$T;=|#M_;C0jJ{(Pm4@Y"
    "t>>-T6wd^q}(joa;CC_x^|5QQG3paKD~gAFmPP{IcpObJaTHV)(+PaBkU%egKdt(%L-^XB5wmbrK&Ih>B=@XYb9xp-_zHGWT?%*A"
    "61(fWIGDlVRA#+8!?O~g8?p`8ARi^mdC^Y`Q<bJVTo?`}AC2tyNcP=W~fL5CV(P=N#wFpv_MicL(treubmXX5FUnRqH+u}|%W-"
    "tVbp)BQdDG!xG(%lhwW$4oqZmu$N7{pU>29-"
    "ir`+Ostoif5Xn@N8F1JkzLfXPLAEgM+?_P94I~gdCJ00)Eh;1{hQz!2=AW1g2sWQ}0umpXZtA@&eP8GCx1d+!Y?`^P9*$%VWtC73"
    "=6Pr316=65;Qeb~MZQ_IoBB?M&`eoMm?VherHw@~(V}rc?@~tfZKd4UqoAeby{$fPqpCz!%cYa%I@Rqn`XtNy798=*D;v;b193#%"
    "*I>(}iS`yVm?THaw90X-Vw#H|fTF5%y3yY=ZMktmWYJLS8D3%zI=cCzy<Tn&*-"
    "yN=iw8Y;J58Nf|CD#f^qWCh*rt&EH^Zw8|o;Ke9G1ix738De1m*-"
    "$#vGdmlBP?0wXbJQ|H}I~wJpZaQ`6mYm`DT#iPaFWXo@w{ZKv=X$8%{8Y23N-"
    "W>s^Go?rId6&o=hxXYSA#k2>Grst7<3>3dca`@7g8X>0}Lc!5{!x+(-p5I03Xar0RDUaZZ2I|K-"
    "k}l1Ic!BDA&3z0r>C5nYnZ!^S4XMb$fXwE?r6x-"
    "`@*Op>e5O<(G1;`}gWxe)_MnF)(`lz$r*V4MNZWKIA~d3o4M{0R|E<2}ViF(%=8jp9^PhI{%iO;Db3iRDZ7|IIIh1OWMIX^Y2P-"
    "DPCKOgx~9y`FCw85`M4b+Q^k$=)TtZ_qDE~Zgh|Q=1cs$krWBPO+CEc%w96>^@Cd=4`ql#4^mKp0NBBX7*;6ZgAAsGrfM5?1}<sB"
    "b8Wn_)b78{GqbTNhuWH!a{9L^XWE-`SGZ}xQh%Erv$3^kHnt>y-"
    ")~DoDE+pc#Kxw?Vf$^}h>fi`v9Xm+Uz~T7%E?0+qR@jBR3HF$upx#OO86jyDWR#_MxBF8=I~q_Z{=eC?UW=8%pR|F{UO~*?qQxw9"
    ";sSMe<>x-@Y^-"
    "(Y`2@%*={W$%kS;Jb+%jiynQR*)ovf8v)$_F(c4$)Y`5<+GuzTr2)CcvvyMIfbwfuBD2(7i1{6Gyz(DQPo77mc<<qCgZ&wRjexOv"
    "#GotRYon>Iy-(I>a+dT%-o8xz*g^;=ekaX+09sN!^`kloK{=JjQ-Tj1hq5B!@Lie(HcfVm>=zi6@(0xNvGwUYmy-"
    "x1#52Xv;YodmGi5vNQ{~+(H`)o|9!JN=pP9Dk-g&w4!0s*jt4Kb`x!Uq{l2~E{D>WWA*u;<!%pFPArloNyC{<(6-"
    ";Zlsw<Og|=KFnD6da!F1zYj}U9X0>hge!<LcszNsq`344g8TPEakWz7TyK0>x3TbWoIR$Qvzg@{NdC4Yc6y8EVWkjzq!hLrst>0&"
    "R3Ea(#A-"
    "PkOzwf?Z%bmQH&z}_3wOwRN@2S<$%CHNdC<>zk7M#Cd7PFv$>XxTNgmg;T1RsFnR{Kh@+p}zDJ?0dWILp{ZypMJUFtOHfGqR|a)#"
    "97stu_}ORe*JYmt6`A6s5*3g1>&5M}Uq@?_QG`bvp&L+bI)I|Ao_?SCwLuz4W85#<WcW$Z7-"
    "=t9|jSn$K&M@xD0`zS|Qo))FEKCMY-ecF)DdLesSzfbzJ_tcS}y{9)XWJOL|EH_FW5ioE-"
    "K;6_zebkiHQL<6fTVjuog^j8cC&^4dn3wtaNlrFAwXKIgPgxItvJI!-"
    "XPJ{c%crPkIV1fn_ky24&79|3F^4pyuIA?(F^4RUuI?8NHt@17=Dd2x#r&Yn$U_;T(1R3IAOLo-"
    "A%+!7_#lHRp{d$Nomxt2_*@%b<kX)_P)A!@puyi42~qcAvFv|eWOec)HzQtl%*Iz)3cvml8(%e+{p*6*_}UU1U!TRsS6vFf&18>@"
    "4f-}Zc_>2^dXRz&1i%h9#IQmMA7n5kG*#QEQ_BHa#^l-"
    "fHfc7#jhl^cr)J}uZ7lx2Syt`eH#xldCa3=1WQFk7HXGk0{mXA#<C(N|W3eqM34Yu9VYt1OJ;0Q+m*^BB1|3L%9&nh!g%n8e00Rk"
    "_1fy!phD%vS2X60Yn;~aQu3a{M%RqXMy1icrsWWCtTc6vn+Rf}ap`5d3|NK!&#`NY%`@E2Gq!c5)PCj?EU$cjHat@2Q2a>-"
    "niJjhgXczjQI@VQ;?S{m=WMg{Yv*GwIKaTHm?C)I;;l9g0@q1f_<A<cm{{5Jc;rOBFG(L2i{h>dO9~;@zHa&g=I&`Q3h80W*fddO"
    "5P=KKNq~el6*VF6X_IIHhsY!aR=dT_8Lw*N8EEneQN5fvAAK71=p<(}9u`7r&cszNs5^;mMr-"
    "q8PVeqT<u8+5D$SHqG<^DeT(~{8X#rnrn5p+32T-"
    "X1wz4iF>D;pjvr`<nYqM5JK@fT7}9e;L;sQXG$yMg&($rFBEsB{KqN3xRt5_a76u#QHv>8#4Y?5t$7+xrt7S0Qy#3*}QXWhSMSv@"
    "^XM@bOdBFuDdClr`93&P%$pWn-"
    "!%7lS%7De1^tu(NM(!H%roIw$rP>|9x6cdoUuTiVzfI;iukjs1{~hviR095=|&0tzE|kO2h`Brs5WQg6jh43u+%X4cdCo%d|Adw&"
    "k%9!UPQBzAhI;h)C~uyvs_DC^Cf?A5=WZ+k(1O;~68l25N)=}g^vHWXBjxo$n@ilZb7NuDpMHoa%jDSTxQl~U_$`C72<|FxEl=j1"
    "DKf1mtmN$B*H_MgWKpodFAyRrEtm-fEotJIe+-"
    "@o2vY<6`cu&Xb^?xMU1yUWsJzwWb<nfxB>NPwVzYNk$VqaJEV$}ZV{>Dl(zdQto7WP4E7;(1-"
    "XE2j&(^1kfKXX);4_UKHn|AEdGL>WAuJXum(dY0Z@Ez&kpN*fkRyyot$mnJ<&gL|EJ%LaHHOi$APdAw*6(o+iCjlHgA@%`<#t$Tk"
    "@Soi*xBuT&BAL-uT^U}RF3&!uaM6LV%o{{eTosBlr>!;fU3nF0PfPlKGmHMbDsiS08p!9UK`&`(lI<*^=m2X}@|K7EJ?y_yrLdVw"
    "6zpw07{(WnG=ld&r0HV)t9#;WnQ!FJ?SW-"
    "^aP0&}W30%MWk$X8ma&qKHzQq3M_miJT=~q8;*Ety1Db3H1<We4$EbPHp_Ip=f&c_so1racCKtSEpN`2In)KRig(<_FbiNZ!r%`s"
    "&~ozt&^QR`R1sC{$^T!smE+F^9r(kqTyP~TwG=9|IjrsP0wT9lVj3nUPXN+5w?^wZ1<#^iKXFedp@gE2YQ6O6Uh953Cs|M>@bC_@"
    "x_kb(*Xzz#OVutEtRWH2Q(Roj@Fpw@c+YU9|v**G?BHjXWsjbnDnB^a}iLcv(WY#g)f$brjTL3ZS(**LZ<Hjc|0Ef|-"
    "*%wR%}vIgT5V&nLp7aYuY&M86+I*<T8;4p&=DUjd+1`;p{M%9+-"
    "<a|ih6ge5kgYikTX?)*o8s9RT#<$I;@jqtM_@&w862m&1ChRU!FfOmcVB%P8npoFYp<Xoqc~G0=E>bWt?S($`J#&&!gAg=;4>{2A"
    "f(j&ffPn-"
    "|f>E_+y2Kcg*?LYA@?iYchS`Mu3I|g%%qA_ZO)zOGrh*9zauiHh#*JWdRQ!7}|0X`gzsU*l&!yG)zr(B}!)!u=90ik0;@{-"
    "57t*cf`}gV^`G3j~g&w4!0s*jt4Kb`x!Uq{l2~E{D>Y{5%W~g~KPR*E&la{77n7k4jFU`iOd9%@_@o+Xyeu<6pwwx3jC%a<f)VSC"
    "<H7Pbu$&4hJYKx6ia+@re$}VMw2K;2yP9Dk-g&w4!0s*jt4Kb`x!Uq{l2~E{D>e_EeCWN^*?wO5KO&N_ZX5-"
    "Yo*m!O>PCc59Q%7dwl!Y7%rq<2IsaLUaT2ey?B&BdwPtS;r({g_!n3nsw!F2W)aJbLUf$Zd=3{mJo3Mvo)JJ=Az3MG7y!IaQcZKE"
    "!8hhz$xXXCWYU0l8q+S2k$1k-nB<IJMjI5TfH&e#QkV8+&+!OX1LI5QzO&P=O~pJL;ToQep$A7bN-zEo$jaWZpqDkBeNh(ZriP=N"
    "s0!G;)CDB*()ri7+q8&gNuhH5>3wQ=UmY@B&B8)rVv#+etf@keazijDG8o%uE!XS0WnYyQ?V5Y$iA)JlcaMK#or6kc`P^_FTo*DY"
    "sfrCZL*@ql1fr_{5Ojw+aybX39Ye)cR}zu!2n7Rsk&%A~ZUoRaO3I<=V;UDOV`#2=P9@o>(Zc=pix&FqQw8<+n9sTK+?n0>H*Gy7"
    "!yX7)LI!mcN$IS!p<H&1a@P&x%uW>Q?$t<qnrRb0=X8_TL0_J1w@`J<AI{b|OxLdJnojIIaINm#3Z{1?vCxijg(b9%pZPBIAub64"
    "_Wo%_ljH}f~Fsgla5h6*T}LX+Z3woU3QOfXlt#h*GaHY}@#;hZ<){J6at=Pk`*FlSNX0+$=ZHO0IIrU~Zl>Qt~`R}q4FixL;O^cv"
    "2G1xYU)EXbM6V7?<hEJ*s6U_m#)7N*6A_3X)pK0h=n@=%5-"
    "^dJQl2!I`Ih+%~iKFDB7XsWhR7k|UDYRI#3Vb*M1u#1er!lK!@FmE<4SZ23iVa9Bnw@XREf@O9K78k|FJGD{vF@wcRv2ju2c?XNL"
    "YNNz#46=zi`uhBj2gpMiqR@jBR3HF$upx#OO86jyDJY$%qr8o}_#2j0L!OOGt7hY(EdG{c4Zm798<$qh#$_3e%a%+jSe7;XvTT(t"
    "y@`#>lC~jOUJ)CY=fuWkiP;z|zlx1Z*@I>MgWfqK<e>~v=s^l95CA*a5W@;3e2~GE&{S=sF8+pP)sSnW1!oGD#l{ucxL&a+alwjg"
    "#jKo}jVrQhSovc%uGn$0U}aKlT$TH%!Rm|HxGJ|Yg4K1gaaGb22CLbF?gRek804W0QRqPmDi8oW*bu`CC47*<l+aXdqb~l2YdwFp"
    "apS;jT-`PsS7j?^b;WF4yEGfu?#)IQ(An9zW-"
    "%Co4NGkn{Mi&6|43k;;E%*?4E|h;jeqo|`sd4w0OvdB6d?v3NPr%2n8Ae<Nbmpy377<<V#`v8Fl#c^tL046*DWi1u>QwvTAwnT*6"
    "rp(@TX%oNxbR6MR#^Ktv{Mg>z8Izlv)g}OQ?)s{X}e<*R7WIGo8ZRdm-t3&zvOGAOsEILk={&paKaVU?2gLU{vjyE--5{1+C=`vz"
    "86Bby=LR%U0R?llW(0je?C)@z2h>2OB#w%<AUfhQ!YbHX7pJhAss*nqG{$oWVpRx{=~&0fiAf$bf<e6d<TRskjm=hH?*<7CS*#-"
    "H_Dt!G`|6Z)DQT4ESH0d79^vCrV05on1;wDUg!tR5BsX?No2psWvP!OSowPH-k;P0~>5w*yLc-"
    ";^zdLOV+72rBiJlTBjmZxvO~dNjlZ0#HkFnbV9r(A04B+Ox*IpoUg@B5L%Fd0^s2W8CpPLgbpr<U`Z${Hmt9dVf3)A%r?<b&WG2n"
    "(px~OGf%<Rb`hfPb<|{bp4X?gGGFzFd;HH-TSrwB4wNEv{cTIWG;C!?>~PLUHTU<)pO%CkNkcb^pa)AqyP>dckq&}wnF()?*)Vjm"
    "*xfMPUbJDj{l|vk_Pz|m?aarhTF$p9S21-"
    "`9W_x2<x_N0Xt{P8?n$@PM^QTsl{445yRB1<?UT&0$=)1+?nnQhKP`!!+CWYoFTfryhmF7b;rBoy#0NX`*)VK=7j;kbT=GOoDe2w"
    "L?eiijx~{9qx-Rbpuw!vMf^AEw5F9+)kIK%g^=21=9<49dn|JEgn|D{NH}6hbZ{D4g-"
    "n^?PS#~9EN3eS!KPtPDc0Sm>l$PGjh8gJbQ}-bcWr#u#Qc!^a*ujPvRw&_v45oypVi$E;SF82>)x}-"
    "A8Wil>)u3Sa!Cc&vcha84a1Zt@hI_CltMk1{b8&CST-"
    "?*C!M?h<CmE}Qecfc)lb~P0UiN%sZ_dXPrwB3VKmzoD!wfE@K!OJtNWdf*6+4zXwmTxrx}2=%!M>bF+Or@z!M>bF+PB*#!TzxfHc"
    "M0;>|aQZw`|bDz8-)7c%O!H^CeduHBkxWQ*=^l)eY5Ks-awe+kephCfUb={cL{7zF~i#)jiIG$s;ATq(9s2KNM=|D`&cMx~?Ar>X"
    "H#Ms2|F^t)BhT-"
    "9O+j)?8VX!t=?KB?YEeTlLvOfjXZYk>yrSD)yj$`R|J;u4gke5A^!`r|yB|Z>z>0D20tJcQyd)KQ;jC@@sb>b2k@7-"
    "wnXJoP9X3;FiIGB>N5y^g!UjuDmA?&ZI{i=&zlN22YPT$Y#wO$oZz=WS{_exIu;%P#B?u3nEycNa`<X&|uo2t3rcxLOmi&sl0x5D"
    "BI5mUouU(G2;#`fmd*7QRRcf3p4KU#Ed(fGUE;{ctCJ;FUB3dh;c`fCoeeEBV<R{YMdle4vrexlYoQ1aZVn}5QQG3paKD~gAFmPP"
    "{IcpObJcZHtKwTL?+I8HXa?CjYkJ&<B`RH2#)0J(cy>LcqH?bBTIJ}99^1?H?l8wtmE%Q&mJ9Li;X98={z`D5*v?oUVoB3&^grS+"
    "vwz>3{mJo3Mvo)JJ=Az3MG7y!IaQcZKJM#Mr6^DXXEL!*?27L^OIe(@kEZlpR~=!6FJa%DklL?WzleYYc`%r=BMEFKx{nS7aLC{Q"
    "%7)fCpNk;|Nqy<m#mFBpA?)tlpzW|NI?YxU<VswSfPXuGMEyYs%_M@-"
    "$<?J?>5Tu>eFMh@l=kGHRNN^>5|xJdDw!+nAvz{3A}=aoCG|RfZRbtVm1bi3$gJ`zcMuBf@N@)jp#Q#<ZstHMTkKM5}*ehW^f?|5"
    "<I{_0w%$z+A>+_4fWUra;PU~)o^C%@`AHVv*}Du!8c^m(vVvW4cTyV=_;H}XJ=+p<6LYylYn@^neNoMlnMXWrYo_jaU-Lxkv(@?%"
    "h>>Rl2C&XG=L8|(C~r^BzS;<1WbZav1fWxbEwBAmqR%@euIXb)NGuHf79mQ`G@&;E^o_oOFkN$%cS#M?tGogd8G4i@$dXjhnX(U&"
    "tKHPuK0JptNwYZnsaWUG_b=B6DJBiNI?YxU<VswSfPXuGMEyYs%`958*K`jYvcKe*?2AoC(jSeMi*9|mb7$-"
    "fr};YY`nNL8!s(>Rd8W(IfBbEvGGzronL&5jhC7x>|TfA<-"
    "FK<dGOzPn~{eyM4<;Ms6YVhU_%Tml<+|YQ$ka<jeTmPO+j;Qyy%#XmlmWUxRAH$l}te|*2G5HgSn6m&x=j5Q7)rg>J;=+a>xc(5?"
    "&>^(o>q3dOEO`vhl-<W9i%I<e>~v=s^l95CA*a5W@;3e2~GE&{S<>zuIV1&|DiYpTx#Xv+-"
    "(5Mx#Y94X!LrMR0j*HeSgg&r5l!Ud@}0R}vI3XzGsVm40Erl4x?lwIq8Ct`^0{>nAVprf;K@hcZN=2PvpP0PJ8x3@eoIK?YMoQ?-"
    "o)YGbYEuQp!EH|=ZtrX5^cT<5^$Y;Y}ky=yjJ%ewx0)@;0b7aLE_#+y~K@n%VEywSPM&7`g*PQ}KXGcPKq@0?SF7<3>3dca`@7g8"
    "X>0}Lc!5{#-XldYJcUYUaS=1f6v?ATbeV_`pnn~vGkl>5%jakJ@0rZ6|pvTkpgO-"
    "+4iHuXq#^GI#F5u2Kl6eeiu6tvm#LU8&Y6`ds1AOsEILk={&paKaVU?2gLU{vkdka{Ll(3~8<LCf;_MLQO@C1}b@uO&y~TXu9LZp"
    "qcX)=~CIY|f_}R~hwC1*KCkWhTW{-73SSTE+Fimb@rhwgDLK*QE!xWDyjf-ANC;)ys#sdgK09cW!T2v!@tyF2^_&C;*^pDy2FqqK"
    "c&Ok}a4%;L<Am4z8zyhk9jBoY${zC7i{rEKP6ag8l80^{d;HY+Lw&q9~N|D2h^&0;<+KQc5pgX7j%f4&?Bc{+5x7&=lOB7M|$oDa"
    "Gi<=<SESV{d<~hu@9bJN8abSl{Vo_dC4+cef)w{7#}(2Y33l>aLMJT9|Wf#bH4N3>*+pH?>k9H6?YFY}E82q}#%CDte%Es8?1Ec^"
    "&=k#ya|)?0DW;uKVCl4s_l<W}77EbB!yM@+gW@k^(BxJDhiF@-"
    "K36^x59|cM?3|&Qfaz_tV)ho&HG|R}Mw+bn;+HY3ZX`ch5!A$~oz}{=Fo-3hvjlQ9J#~fqNkN({j|c^g*fng(B*{Qq+vgd!75-"
    "OZf3XGus6B&oVCW@BcG6C*@KiWl>7<d`Zda5C8Z3MUr)e*DEW$oFNx~S~SJrVK#G+(oclK-zR@sO?1`ayyJ?0p?20hWO~$apFb)d"
    "N_VC7A%twMmf^g!iGLw<{pG<z<p&S@Hcx+$xI_<`mCo>pKQ3H36v5NUgC(V<zvDk_6iFK@CC$B_9uMvH^tfq1caM^%FnE+ag~5~V"
    "!#pj?uzJ!Z#nYG!tEbGV-rA7gIF1Ae>ZfMvq&DiIhNSG0?U$YrKfDyRUur^J>-"
    "p=i+@lP+$1D4ldz8a~PqIvSTD9);JZatM`O$tdp4ZKjr>=SOtT$&}@(Mh8*3fZJcj}2AyL`&z865G$s3Qn1$Up(`aDxmjpfExQ7e"
    "ufm6crn$^Y1=ci}&TM#h*USq-U9PKT8;vXW24wSw5UeFZS^@a$lF7NiT8}@1-dwy>!K-7rh4XA_-"
    "c9msc_AMSqW8{$w2UlX0U6G3Y=7^nk+*E~GF*2Ny)JBoq}prYnd(S##zjK@MIPZHT>EUeDld-"
    "Q0U^n0v2s1n|`oo(Hd%%p`b|3wUqx+H=7XaqmrsSX(~^y>E(p@AKl`n_ib`&v@r;{aL<~hcZN=2PvpP0PJ8x3@eoIK?YMoQ?ZMBd"
    "UL2x7Fl^VwlB=aH`%vr%QwAt%WQ1R_H%pDY;0edjcvIO+nzET+Zvgyt+9~W4Y9GUHnug6WBX2Qe82UwB>SV#$wL{U(1R3IAOLo-"
    "A%+!7_#lHRp{d$NT@3Wev^vkmk2|yR{myKBmxC-HvaEBN6KF^|0r76hu7eNxitsL%(?9fb`iE{mzw6xoLl3gNe~OJC%W7l8OP1^}"
    "Fh6Ky{&99VJxD<X0$>LlVpySs4>Fh%nyPKo)lr|!`|@n;{D_Tmtn6LRRez3~ji2&q_H)N<?8x!=PdV1vk;r798es18UTo}WfVs~n"
    "v9Y7EgF2gH<L65D2=kyn8l60pAqqW6K?MR}2ODBop@a`Im=c<*ZPXQCU#;h_Hh!L)jUCGn6?`6<ja~V|{$-"
    "zL!!dcOx{L<S#*Xaqx>)+o#;+f-"
    "v7;9pza$w$(9we~Ur%b|V)lr3&VfLu2r=kD0`!2x3@)TVf(IB#z$6$|Tc*q1ewl#g<YEoJBoxG#Okp~0v*}wdz;!>(rmlPp`W`cz"
    "zGb7bt7mb$`(o42v)I(V6`Kfl?kewo$!P2DWIfBdo%KcAyTRjxpaFcyfrb}UAi)C+Bw!MZsy)*UfPR^R=H&PdzL#y7eM<nqpK%#x"
    "7vkTu`S&fMJig^D^>;)3`;aN<wD|X}EAJou(fiT4%Z~;Z_|Z6yKUx0<2K_0hlZP@yp$93bKmhDuLkugF@IeMsLQ}Pky4le$Q_wsc"
    "3AgV4FLRe4TL*@tbN|{Hj>?hv9~*|@s3q_UM{O8}E*Lj9%CWL=REA+Vs-eWYa;z*IJun-?QHiP=j%GuN59XYJaPm-wDD)r&6$pSG"
    "Y=~in5<bXaN@%LKQTJRVyL+CE;poG^Hio12HVsFg%*L@bvvKS!+juo^3{WWLQ52;l1yrrKR!Xlkf827%g)T_7>w4q&*7YVVJV`j-"
    "lCC!{nOVYd`2`5aWuGXVkeE*4#Da9aiR@9hA^!~mB6NVk1P&k|P&w67VNzAec20e&49A*<?W`LO{W2%c>sJ%@X*Qg+D0tyS*ZS3@"
    "#oY=gZJQ``;clHrQ<iBUoSrq0rYzGyI3@e5;glr54W}epZ#X5NEyC#)@n}Xe6Nl52UbJ3sW`#VIAqqW6K?MR}2ODBop@a`Im=c<b"
    "ZA={=mJH>&HcoGvjnlRz8@iCft|@1>&BkfFF%wSP3N@UOp*CYt@WL58JRHtQP|0vcZmfkfa`7pgkxT>O%&Xe?<pt>V_GD3n7<3>3"
    "dca`@7g8X>0}Lc!5{#-X(@h1*<vo;>>@%GCFq>QuT-Q`C0<3GPS=%`eXDzQsID6$q-"
    "SzILPyuCAEG1G{Qcl%P&{wJnTo0SQwH`KWXS>2#xyu{QK6ycOeXXt}3gP+W$&%_)CoIC*n?iN{<qUQX&q{31aQ4d!ew!o1y-"
    "a3H_so$rc;UCn)M?AVfYSx#aB(;{Dlgr+X)oyQu&=`PIQL-kNI5YhJ!vsNg<^CWBiY@Da?+uOa|`xnoZImN*m{?Pcp&-"
    "PlGv%xA>rIiA@)!yY}Z}pECg6MXUXToc?(|}&f8VvaDK*K-1D|W9J&~<ZdlFh@9+Gj7ev-~(oq0F-"
    "Be4BR7O2ikrZCC@%qz^S9l~Kbz-l$@fdmY^5G(!mp!&{K@Q-B8dW!3nDoN2daHg4rbr5-n52M`qEjEW!}(UBXq_<+$U-"
    "l#qc7NcJzV%>zby-PX*OIqww|<LdF;Xk`(zX@*g>A(QM+v!E^b>-"
    "TAY`jv{;uZz@pCN79~VWxF`|U!bJ&$8!ldZ5mdcT<;X)BqR@jBR3HF$upx#OO86jyDWR#_MxBsLGWA>=7j1Vllt8%Q(z4mOWVbEj"
    "&W_o*v~4yn-Pj9Z>B?+edN3Q8BpFe-Br!9>CH?7I`ph23?DtLx!3{FBfWinKWI(|K3J_GER9yCuPU<}pch(Az7WI_!f<C(<aYn;s"
    "`A8kEEPFvm{XXj+=fUKWk{v5O*;<|}6qA~7%1SS<V=dc_rqG3~b?&a5TgO_l8%^PgeTxkLoLa|PowAO#Cadw)bL&_u+Obw;+dN#A"
    "gdX9V?B|86I_X$DlD1yk%^s)qBkdy(Wr#u#Qc!^a*ujPvRw&_v45oypY8z8?=338RZCo2O8`mt}dAMc~mcz9NvvKXrY+SQ*9ifEg"
    "4c9E8NBC#KZ2Tj4EW$sRV&l5x0}a<DT1~hvAF;v}?|kck@0?SF7<3>3dca`@7g8X>0}Lc!5{ybLtL2`Ol{D2uISIqVb-ObkuAgOt"
    "iTZC1_xH)4mV{2PUe@bH(7mOgvC$H3h3nVWh1Tz^3$0sjk8u6Lx{!no4%hWfu-=v~v?1R?!wvbI9TKY6RlXsY;=+y0TX%5S-"
    "<DgaBe;I#ctM2{K-"
    "i#y2ND>lJ*l^(7qzq(7e!v^ke6)KLpf<A!;K{y@*A7hnKm+qNQeAe20Y7S$rBap=r5%MUo#1ThkN~(!A9AHz9Z?S@5W9M;Xo-uI$"
    "I{7mWz{~AuJm@t2cdeINUfYLL4lG$Pj2{j+GAPAht>)rWdapS4D_Jr4ZeFVZ(Aog_{;0Fm&O0-"
    "FsnER}h;LPCVR{crD?k1n&<w<*aSEc`fgS&CD^Ekv{*u;HUtC1q=YFno6mTijpeIwrO9wO&^NdRF|}pzB~6FuxSy~!p){cb-uNqe"
    "HYu9=CSA=;nuXhv$tfQVDrVi*|Lkw;g$s847bL!r!oCqb_WL+NYDTR1JzSAl~P|)Q`Ie8E7ihuysZuCcw2kY@wW6E<<_}$ysb0uw"
    "4=Y3?Fyzy3Zs~$fU=^~%gwDnMWS`JDcQSoyVbTOK?=8?ty{SO!Kk;muHjZ!y4AaMD;e@zkJhcWWyo*qkayvQY58r5bQf+*q`PqYP"
    "+ETbTUvhm$2*|tPo<nZlpzW|NI?YxU<VswSfPXuGMEyYs%=aiG?j$m`96M`k2_=HqeXTNw?ECt?I-hb+ir1%I}7IHj-"
    "B=ncjnB;og?vaM^^<qazQ@akr++kj$DurcN*g3&dYzFP(&We5QQG3paKD~gAFmPP{IcpObJcpKBlJKwVuEFxFetWcP!3wxNCt9!d"
    "(mAAMV<rsc_eV0EN4j(IebFF&}p=&_TF+B|h$6i;ufE;^VG<$J>=dH{tGscPi1}LUxJ}gAOD>4>-)=LJA~!fPn-"
    "|f>F6=Iz5+^;X^qo!^7Pt?}(p2CEI<f9<sj_Brd*52a<WhZuVPj|40tJ`we%`C6APqk~$ia6jLN+pp+EX&-"
    "X0zN$5g7yMDeW#}4*n7h_MqSMN!lsBlkGu7`VaJ0;x9h9n#CZ!rJ@1JzSAl~NrQQAJXC*#=DSN9=YB8*s2(hjpg!J;)1qFZ%)>^n"
    "*3<MDn*~$<vz>dv}H8y0VZ=??XA+Y(p1~8uR4)`QB&tyiQM!U9S7O=aNS%moi*RitAzfcF;WBw}^@1z9q8@_vJLkzFk@j_fI4Wg@"
    "ob@_x0C!U*6);&V9CphW&}EV*&>fAgG_Jsg?SuDXF7ulcu*9_I?VRv{tG~8MXTz`E{z#N++*pZzT;6__GZ6I1eU|lvR`7ir6piAU"
    "ZW4lJ!VlU$0MEU$0+VU#~apP41$3qu27Nhjoj26xJ=VWhg<YLl^1Ub)thA=|l&6(uoeP<P~|)lvm`zzBKlME{YDaQ}ddiE(UohLl"
    "k<Df(it{4mQNFLJ1#aFeNlq`<ObKH6%-"
    "{JRcA2wrqGH@2o@lpyz@&yQVyp>k5Y!NiIA*G#?LTxAo92VumhyFg_msh>wR~;^Sdgd_2@ab2KA99%W;x*8ITv$U_;T(1R3IAOLo"
    "-A%+!7_#lHRp{d+Qoth8H5-ZQgqiyr?XwN&7<j;KF1Igc3&fQmv+nIe-_YNNUhhF~qqmq!l=}pa}{X)q8Qjo3_9$6UZ@aWDvW0V8"
    "zR^k8rZCUR0PUq2SA@@KjZidL04bbC78=%K>1g9ZKV2_VwfHvf!LwGVJ1N2lPc7`W<aN<;ttep4>x&0TdLxc`6n7{!91S+RmDom;"
    ">+tBIFxufU8hEB~{YdwD*eW!ai`c4<^EqZ!pZ_!iPs5-"
    "T~d*P{NBn{8x8iNZ$>r6V61;d%d5)V(m#iUbxi=Iu1NoR5)Iy`H6XRG`dr&EL&bRYqGz+na#QXs(t3?yI@jLJRJ*}7z(9~#bC7@t"
    "|d&G2l`d^+ozPiHUYQ^V46hYgwfHr8Y??V3*wJ@enlCa&!Bv%WzD3>+X(I~7wW)lpMYN97GVT&_V~i=K~4|2sdH{&&7D{qI~)Pn_"
    ">%PgnT~;V76QDU4#00?MjRpXO_P7OK{1{jf~ybCMB<=W@3FeBHX#xkV)m&n+8EcrkBX>f*q<l#6ovzb+Mb7pzNNSTf@9LNdIE7th"
    "%<K7PP5=m3KW97uqmeyXNcDom;>dD1EU`x|%X3)^_4R2$Q?F7(9Yg?Hd9=NH&Lk^F7h-"
    "jUwex_B@ArrcAG+*yA)Cq4gCZcT@mmtGh?e{ah@&V$J#W!0qjwl2O4)#xO1SQdSGef`oh0*99t1U|f!pSdg9|Gko(gDbnD9$s18k"
    "MQc)`uf$8^z~8c>sOERGk2w@|E|8}HFMRL#=f4A#=hRp9`(tYW;%H&Llk<Df(it{4mQNFLJ1#aFeNmV`>2!dVOjL$`FK5NK3<ED*"
    "K!#5`r1x$ejk{R*ALm2%-O1O6;L+CQX+*V<y6xKBe}<(ikrZ7!D|aJ8D4j-"
    "3*K0|kMKsKJB2r!(gkmJqzm3`Nf*4497<tRH+gO{4L6YUIl@r^1Pd4dP&JiO9Tg>2lx@@W*6sC6QJbb-"
    "53=0I>sB`w2Rm#|S+{CVTDQ8fpTc<D0xXA3nO!xrX_x)rF4RRe)Ii~sOOZ)wRX0jssYY>~t0~_pn|2#HY;H>DYD#v5u&LjhoBE}{"
    "sbBh=C(^l^r`afp{w&Io073oKOr6w5J=BntUA6(!d(q8>q6XB(_i(M}uf3{yA-"
    "(EWdR1mT4GrZ;b_+@OSn@>GLIz3+aqhKbPrbEbUEk#*a9zJ;Il;n~#TE}+mb)};?MlyS9ZJt>y-Lq%T}jVry-Cl>26G<HnRqx@I6"
    ";ICFqpsr1OzIl+OTwh=ic7*)_e1#sNr>WUXz7MPWJ8a)&k6hEqNE+%3a2m1r`WzEeuO|E9c2?U(JwPIZuB3B8J@RM~>SEG354947"
    "t@$)wdGcD!j|w?ylwBd~%8qgAOD>4>-)=LJA{va6tr1LQ%D4x;U@Nyg4Tqa7fT*_x~fa&qY^uO?W34zwa!<TzI!&_T9-s{Z6h6-"
    "5!{IcRHSktm|sN9~1lT7sbANz4(3iBKBn?3fFRO4?A@TLlbgPf(ZCQhZ<l|fdmgQkiybYip#sGI|4OXFXXv+e_$@&%SWPzHFHrSx"
    "rX-_=Hk6v-+w$d7avB=#fKSl@nKzEd{!6R;^M=$xcDHM62tp9aWNY^b|mLchf{|zG$98ih=3n-"
    "r~w8QNbmpyDJ&h2w!DkF!y$>{b6tFp!<`Q|;^L9GXrYqAho-ss&=nVD2l{csTzr(<`;RN);^U~e__!)AK1xjY@KFP0JnHGK$F1!7"
    "M?cvR@=%5-"
    "^dJQl2!I`Ih+%~iKFDB7XsWhRH&JRb5zVvlQLgSiw!Gts{&nw1I&Z6T?9}1GVs5;CwQlxg>EA<%+Z#Sv*yr%+*1Fl#sdcj_3u72Q"
    "ok%x(lAKoIlg49t(!04Dw>Ny!U+kw3?~q_lYq}p|rvP}kL53Dk7@>m;B3PhE>M!e1`WxQkbD=}J?yJ>${@Sx#pkdd3&vJL~+0s~r"
    "&ocRamP?_}mfJCWwrphKvpE;HI_BK7#8L~N_3qyDi#YfEmOcFEC)$J?WM~0}5j@C%f(H~Js6MH<axeNyc|kXQmS~&d%XIeqT+WwZ"
    "_eAoyCCU5JA6cK@3(0kzCu!w}MsjB9FBU8@e5qT{d9kdZ;frjZzfM`td6k2~FLyTPU!JVzyhyOb@I|i^zfMcfd6kUV;j1LK4__s8"
    "Y54l&<%Rb@qB%*ZK?oYaha6~lK?M>#z(4{f!KmCcUDHa=`JtTbyW#7V4gFV(-"
    "xj{En1QeI_1pzhc1`#;CkDzfpf{PPzgn>M@NHiVeESpw-z1|^_@*cH-"
    "!!sMTaS;tb+ZQM94&S7P=+Y<AO#f&fE{dzVTBSt$Y4rnD)&*B$dZ~q*T=V}`S{*7AKzq0_|4+6hwZxfC^s$Mj>Jbf2Go}Qi}r!|N"
    "c3k{vx~}%kL`~5*nUzUb?57SDtkaQ=S}bAp$t*zK?*7m06W+a!wMyQkinGDRPLj$n<Y1Wu8%}McmKD@?BV-"
    "~`S@<h55o6H^U=jdc0Rsa5aIA$zDB;w3H=WViy3}gh>!33h35TLe0={9A3yX9&3ik01T^Oiq?3m-"
    "M4<;Ms6YVhU_%Tml<+|YQ$ka@kGgV}<n;MIK8cUAef41pUc-+A^YO!S-Gv{A=HrKaY5UkSA3r|C#~bxgZ(4llfszj$kDnT-rmdef"
    "KeF%DVLu%a@=%5-"
    "^dJQl2!I`Ih+%~iKFDB7Xe#$n*UpliKF`PK+hVhaA3x^f=dAhoDe+A|7tO~{nHqntnvb8Bj3oS&we#ne`1rXjK7Q(@)z7*Y-"
    "_Cns!VNOCfWinKWI(|K3J_GER9v|iBc;5c(|)~6r~Uf$g4Fp_WA{Yzw`IxG=lH(f3O^yq5_q`BrpCiPIaA}Vd`#;uTF>dq26lJZd"
    "QNvWdjK@&UFr&@Jc^=}q=3o=_m&dux_ej7!F4S!b=Z~e-rbSz-aV4;-"
    "qnkKUHuHw)vvSNOL=W|vq=$qdi{M{hXoNZa6mxa)JlESl+;nSRnrHwx@(24+NZ5*ll9@8JjLO+T&H!hz+Dr4%XQjsIll2dlWh|}{"
    "~v`?9z{_~Qb6T``%4LSrhdzZoNvpK9e&Ggm2deH@VzHp%Ei~FOMTx<m-^Oip>LhheCxK*_gnV->!80a<Pf0)3?^^@0fEY?mI{-"
    "q$~JWR5Zw2CVM7mSL)-"
    "Epzh~Lar|32tRj04dA4%?k<ZmnI9xTP}ocxg;Di<@|`S>II3@&WC>qI}&iGJkb>W>_v{<)S;^rIgle&iHee3m`<-"
    "sk@e!v`8v0KozV1XND7RG3s%ww2R|;J&+stvpn!mE9PLMyG9zM5B{7MxxP$?D0=OR4kA4VDd;=HK~I`(dbyAnqgIAORT)U9*zF7z"
    "V4#0yE|;7mTo5+wNI1Ls6{f2Mz6eBb;G{gKThY4`)AkvQ+NNIxPPunx503_4gM6iL9J9947p-"
    "{EbZE8=ihM<jai(IXiS!e(U=5Oh{ojfR5T_BT%s}gloO4eN=F&Xw%nk9YYQxhfPn)7>ZVreqo$;evaMQ6w`$?utsZk7?y*H*ZqFK"
    "fww^WiWIb!l!X!jvZ`QNMEKGJZ*7c&$`R(H>plphzL<&pFsk#mNdrGx|>se#cv&JntPc%MlJ!^c*i`$l?)%68e29GCCmQ|P9oli<"
    "rb^n{adxsAHB937&E?Fm{ak<|ejq5NNzqMiTJH0ByV7!%$(B`k*TqP7w!4yehNiikcp+B`0i^k`Q+95T)ul4-"
    "3qfhKxN1r&ijy@r;&<We!h$bejqfhMp`*R#kY*}ZSw0Q8*#JzPEm-"
    "2x2pVaoByq5N#lwIR!@?Ks;Q<<Nr!JJ<xCkQRbKmqV@gA6U8FhU0xM6e_jRXe6jhhABb_4+H&*u@QSO*Lid0i#I^{v1u&-hMQ-CN"
    "5d@ooLFU??h8~=F*hh6OX23FEN^u&wA0c1mcUPCH!eLJujnVdNgx1u-"
    "_XcC_)T6kN`d4FoO#zjL^Xa5iAKs)t2evr&ks~IeBoSX<O|@(-!10a;XbwLQB#aO`nN<wiO&rubX|-"
    "*Jj_eh3bu_U&X#@xsw)6zpH(6vp1R<75iq!)xONu%&>n}A9V;r6LL_32>3yV8emX?1P?Hf5}2x8)Rk4Q%$@UGoUx<&(ae&$IAces"
    "qM2QDamK!_M>DhL;>@18ICEq!x)c=7#hJ{Flwto~4LqPg0RVMVEj3aZ^(0kP-I{}?S~Fi^Z6HTsdBoJ-"
    "S2S~0gg8_Rk>N8VUpAwePUak%e;AYpl0PlW-Jj-uF5(_8$4!rvn>f+zm<;Y&9o(~-$=iq@$DX1ngvXNy%jz3Q>-"
    "#Fwr%Rq*S@Pr!#Mv1eh_mzAb7h0x#uyJIe_J*7NGWXR%B&rjja+sWJlXP2faOSVquf20JW^Ikdf`30SU73yDJ6xTb8WA)*`~eDW-"
    "U8rH2Z9?vpKmz7R^b@;b=}5pmUN2AexgPp3$6KRE_3J<f;V`I>2B82M`dboNB2ssj6&4r&ss0M}-Zo)AL?grsQ??xl`-"
    "vbC#|tn!B;SG}n~Abobx+Un!LGD2h^&0xB2WS4uG6K6)|Ias-s#tL#s&jOXqOA^S@~x-LK0_F|!p_>iT)Tlc3IxN}d1kOQS4-"
    "B_HHu{dX$YNPoj8H@9}88qLNu{eJuV{u+WzeMvb8H)=iUi`D1rf{RrQ2;>IR7!PJL={QlC7W;{Jw=&&FKoip9HrLt*U`6dW}|Pxu"
    "0BLAw}@++g%=xr3zpe5TCkLu(X!0j7wx!pv|y(xqXmh`6D`P9qG(ah#6=5rv1L(iG)D`&UU)YDt>_dX1|3L%9&nh!g%n8e00Rk_1"
    "fz1#bkf!*%i}(Oc^oainoo<C8!2*`TwGHvT2Rwy@zH!*8Wo>D%%`PQ^J!^Hd|JF$pLF;vZmUl_;?we!44>s}e4xP*e^%)vp#~vn0"
    "3ULo;RO{)@Bjk|m;|G8({#q#Cky19Ox@A)jSaMA8EDIP<}F%Q17(4{yetFFf>uY%^J3ta8Mv$q<R$qi6fMb}y=Ym2W<<+6(3Y>nz"
    "?E!J#34WaBl1v&DD)r&6$pSGY=~in5<bXaN@yzgQD^3Tvhv9Dadq8%T(RKe(TasIi&iYCOSEd&j-"
    "wTeN)WBuA>wGoatKE&ZS!$eLeWJll3g-"
    "dc@iI2m&C_ai7p(i9_v8#&Pw(9>rp2UWr#u#Qc!^a*ujPvRw&_v45oypavyc6(kJu#Tp#5l^2W6I*fAg1ZpB9nq7<!Kq^oFCwmSa"
    "ECxkWeajhvn{<#$&*W@g5^k-"
    "arT$95i(V9fMidI|Rk*Z$bM>ijF$`FMfq@V%;u!9XTtWd%S8B7UH)jp<9EA`17FwaMqx`@`akb=>wUF3;eA{?6X)O`G7sotVL@+s"
    "(#Y+0>akfmr{=aqjt;^VsH^p4h7#m9Bsn^;#L*RzY_+MqukojjBw3Oz_c1p;6P8)8_Ygby;95}L|=)Ma2_t>>>k{yCBHXi-"
    "9<^&jz3CZZeL=HrIES2tSb<A(U?vc5PUHzcT8wEiVNZc0$8Xj8w^Z0ZDOb2fYAt<N8VP7z|zfduFQhZ$T*fdmgQkbp@rD)&rRvi&"
    "j<?a!HrZd!ExXlLAf+O!a!(dMT4v}Mt%qpgPdv}Mt%qpdabX-l#sL|a$t)2;YKvI<xCmV{!Bwr^y-"
    "ZDr%$j@0~bYfchs5P}BqAqN^>P=N#wFpz*rFe*1qSN8of5zR@D9c|TZpl!Czz|C(na7*^?w&%n^S@CVJh=H<_*p`*VwuBvtwhzR>"
    "?Q=13TUUJBa>Om#(GP7q>)8{6e!d^%p$t*zK?*7m06W+a!wMyQkinGDRPLj0e)P*kG|$H!OXeGGTXM{3+d{!bJ9f$}+L0f=9r>*7"
    "k`g!{cYd;m2z&h@;wq+2s-"
    "q?<p?r!?O0B%521~V+>yf*bc;)|mXph|8kRG{vBt3FB8!oN4<{c}fT#BSHib)D6t2zB$XLqSk^H3?x45MASKpYX=-"
    "<iL6mOTqNn4`@ty4{1xBW2a}rPVYG)#&26Unc8$eSPoR`ud&)1&G{dbtial(fazHWqgYEEaGXjKWTk^-y)tyd-"
    "8R8Uot*L$8sz;+SA>Sef`ndm()DbzGUNy_Oszn`~AD`$U_;T(1R3IAOLo-"
    "A%+!7_#lHRp{d+QT|D>8WIfNv{Uh^nf8TuEzc(N2c3~{4TS}LxF5j2yvWr!h-"
    "Nt>{ZLF_}k9Ena7S)&3#}DzbE|F`ax&&H@>e)AAzkll<c_>2^dXRz&1i%h9#IQmMA7n5kG?n|Pi|77Y&tH9X@#kqxOU)D2&&9`U@"
    "zDb2L<bhfJvy)poY8@7<{vDYj|Y;nBszEz9}l+0#{;=}5gpu#j|bV5xdZ;4O%x#p9Y}y4aG1e`6iDy@0|}S}qiWAmXB`J*vObVAS"
    "wFCFvC)Br(2Ndl%%|fi^Xbs?97l)Z)8V-JbSOvPjuylxqUyVvk91LWB#YyCUv9idhfNu8N7)SYgE?oHog~yC1P$Or4m7-"
    "=0tp^qAOVwLRBoECiU(w}o|EA?I+R1YF7`jID5v6FY5>=UNB3sn(UTc?WHF7RW4rMl9WRN2-"
    "(uj=n;IxFjiO_T#~vO15d)9c#K7Y%F9xdrmD9;X8KTgG6jUGpcCaCa6-xLZgDIh@+(%t056E;Z&&Okn+Z-"
    "LAnvchJQ#v|+lz}J{m}A+cI=&PiJJ}ZYGqh4Mby6KQQ3>T!bW&<HE!CTQXt}tdT!%cFv<`WaNw+!R2kYkVlRqs>oj#6qGFn94TZ)"
    "?Da-tuZPb8#fbaE)e<s=(8)6b4ZQ53@C$%AF}rO)-8EEef2*L@k<C;Dza9m|IQ^uGtW2a-"
    "Q6%bh;Ob8=S1t$Q5<vTn#5b|;o^COSQ|VRs^%!zc2w#-"
    "$u^Do^C~c{*;x?sVH;pQnGUx1LJ4^ypL%0G*yne>l~THKz@EeV#sO8~<eEjpnqmd;Oi#Mcm%7lY<gOzz;gq0D}r7cz}VFz*Oy`?s"
    "N>usv*zC(?@ghY{FbTv*?=9nFaQX&g4|;*{-"
    ">Gc3>`^$&OWH+*~~S5*N>Ows|JmpQ1Cllo>T9#l?o?Xpb71qkF?S=M|hfgrNyJC_x1LphFEXs6c`T7)S|B)h_BT%s{Q@uP!#^!|A"
    "!W*f=y78|UU?Lq51Qn&#s9n7Mc^AKV(U_G`R}i;Z`2@qAHSZ0KP;Qb@SU&ok-SYdyYkP7qp<fdb&+1{qpFVT2AYh+s)5s&-"
    "8GkOpPNFqpGqIKMEL&MnhgbS|Go&&8#4*=ad{5tlM&$!dNKcj}@VYM^k+rO2eTsvBjvRHL|Vb}r}4E+(X#UCc^1yT}auk%1h^?)B"
    "{o;qm0bvg%Ut!;{hq)YZya?tH#jmmzVX-"
    "@Gm)4pMY+ojsG>>#wO@S(L)_$&+OTrcYm9EEEaUor^(PP~{{QjxH>|cXZLR{(T`kP!~_uzb`(me_vR5(da@x7hjHM8>8m0Rb9o@N"
    "p;jjC6rImNvTygRO$e9aZ9<5ez|8I{jx3{{ZhZ<Twcoi^zubI&*gje2y@OkT~`U^Q!-"
    "^zT2fBgc1WLuz5G+y4!xz?fsTJAfuo|U>__`PKh-)<B!63$JbgU&s(4YNv-UxmwdeKqt5xgkSC%I%y4ttCekB(luPke3boFL^{aS"
    "u;ulMa2_gZGZ*Lwf@T3?0N64oiYzLg$wEm6s%YrTJclMS=hmvj2q$wL{U(1R3IAOLo-"
    "A%+!7_#lHRp{d+QUBwK_Dkjgz8@XF|Gig5FT$ztIC+6dgWzCFkEU<NSb74N-"
    "Sa`1J=FEI_xh?R~<#52q=D7H%i6WwAQ+#Ybi;vCA>?v|TvNiHhhA8wP1r-"
    "Q@9c+kUg%Uo<U`l8z_fgj|gR+jv^Rd}5ADfTnV{5~FY#y7BP5ENmY@3fw%YGU)WjwZI*Sw`i2U~mU<B9m#l58?jYgK$~ZHtes<Ln"
    "W5KZyhKP=+Y<AO#f&fE{dzVTBSt$Y4rnD)&)WGK00Azxvp+P1*QRj)1l<%*U48SZRHmk1kb(^YK>Rt1gd%^YPXaw?w!4_2X8*V%="
    "_ukGK2c<E>sRx@~5UU-"
    "$Y)m7F5PpaTie0}eB|kOB!FU?2gLU{vmzu4N?8`|wcCTIN=cT)W&8w3US!jczUfVstBWy*v5ZcqcyHEt^j+bpk%!NrIi|PJJT#gR"
    "A?_I~ngsyaF6%a3KW}KG2{72oxZwKB>5JGlt8V;ad9PQ(i8QW7+fNIp-"
    "1F6UpC}Bp*y4C3$EUlI!|N(y9;Vq+X34e!Mf(Ijld`LynY!bUp5I*82LR1@Ma=m#wcqu6l=v{qNbXAj;tJ<jJz?(kELUrwg~DdrG"
    "OJyI6#*=<(D>rk7=)mh+j{J<M}a`D6ow>2DqX6jLOnx0Dq30(rEw^U>p{yg;7D<puIICohmENwgb1>2ZapB^gss%U)9MoW^ilPp)"
    "R_q&DiI2FgxKE!$q{uPl%6h3%yanju-x<c+?k4Vyqcepx4f+WGIa-aO26$s?6Z=`SVaf7S)FvhH#T88Gg~dbi6M;Ci=9#o)TllUz"
    "G~(ytCr`qB1zR=Umem~@+G{p#?1Cf(+F&r3J%t=U0`8emw#gb+Be00IRFs!u8|Ye)L~*3&_u9Xd51k|kDN&w93`64A3oK#rc}Hpt"
    "7QS@t3aC0;C}TJ$2fvtHyo`-^;Me_1ul;;ux_jb1cH)3bgkdf5=mUbg-_)j5g~gAOD>4>-)=LJA~!fPn-"
    "|f>BAHUiECSlxOtT*Gn(8xWDiAT6)npnBFdaZ4^?bCZ4kB%j;RMw^_)X&B1^EsB*~RQjo6Wy~=9TWqxqo?rqGv{9E=IRsW#BC*um"
    "D3?5IOEUPZPr~Ud+sIFE@o$Dv<aT}m--!?#9rUW-"
    "Y+p^|rOJLThy(I&*tzVDYy5?#x$N+8YwS#uki^AxyogE@{fWZU~ARtgV)ly+nRoRA4ZyCQm7dCWi;#uqYYhQ26@y@p81BlvR)}`J"
    "p<ZtvYR}0!dX41QSsC~ESxzW2^EpU<dG3i6+OYeHe_5DFidVdj<KIXH&<m@pzMTkKM5}*ehW^f?|5<I{_0w%$z+OyQLz+qX74d)E"
    "~4>?u#F=sw~$Z_fqOMVr7$T3`r_aA*U%%=|t^YnhBKIw64j^b1GoA~tcq&|JgVEP>M0#Evb$w@*DLeKy{<Uqp<Dv;m-"
    "1`;p{M&+jI!a)+f59eg5jXotj(5HoKk3Qu@#HU=s`m_kck&B)04E(gn=aCDh?+pBuOOKyw;OB`K4Ab9Da&&;f1P&xXP(M{uD-"
    "|YHRnx|Oxd+jTo0#tT*^=)0sjrca1{nT))b9EH-vKjSxs*s*l#)DOR&)AW*JraxbE;d(q9m_db*8Lab!PuN5T*P3<WH-"
    "n?kh#@yy?g#kj}n!`i?|U=*W%jPRBZZr)izOBVYEv^ycB$l)SaR^sV*vN4mw=u5^npy>atZ|IY}Ks6YVhU_%TnoFD=R7C@i?kyKy"
    "SpY(QLXTHcEUFr_YJUy>heaWogOD=tU$=1}@h57a+A!fch=G)hY`R39|IN!Q*eCtckFuP<E_}0~3l<u_n#uCg`-qp_@-"
    "Fh}Oq(60c>JWw|<e&r*@PiIDz@P#N9$+9PFjc##D`d$mpX*{*!gO_IZr5#O!#MhDQTHs5B~Mf>WU!PFXZN>6OaDHyuI3USxUTkXS"
    "v{lg`)m|PU!W_K;wXtilIKgx9ZK&8fA1H`9V#W)jgD`LL-"
    "C^vo1b$T9Y1<R_2))L$B#rOj>jdZUG$TQ3p0{)nAz1%#Z*aUR6_+6ofKNOwbEO%->*fjr3>NVTF>8lc|0n=fIkvV;>Rx4#-"
    "nThcA$9FZnwuSTK<sx|I)u5C?2&HOgy^vuN(2GT$qVRC6RkP`X;FxMkS+JJgS$Yf8MjfExiQ{g3y8t6aWu5$j|}`BXn><1WQ6uwP"
    "U)tugUtQmJ=&_Y~^2<;;~h8X-"
    "r&l(fD!6VkyOAbK=ssxils&jY;C4cuazp#ba_HI3Bwfmt2s0#>}3?Qi{i(yjY&TXHF7o5P}BqAqN^>P=N#wFpz*rFsk-U_X%n;x6"
    "Vo78;{$8mUztaKgQ!@=HK|J`8RIMmw4Rrc*f%^URY7THC<)YLlu-"
    "x!IYU4S9PnTPTUnYi|c~pSJnl`?Pgs(E<xqvamghcPsnRKo@iJX4CW+Uc}xU+*MO7b*|SwWy?&#)elpIx`O*F3#=WbQ>Zph+lETY"
    "2Vd}F=Jib=ggt~&M$yy+<XH8nVlz4L2de-EV^{mN<Yy<dv2oyvaJf1vRxw^hm>YR^LG7hG;Y#dDO*n4d1%sP>a9`8EQlq3p@rz9p"
    "^JSDNj;^_r>k4;NVxOiIPD#z2O*@ImJ-u)DCAq5gX(4c|`5*VnRdXpN<wteagQ9LzQ*!H@LsmUrPuV+nL&f0kT-"
    "g?%wg{h5QoOhbb4wJ;w7B(fGvBM<s%$S$f*>6QxF?CWMHBkxWQ*=^l<t;T(s-"
    ";}7b3xl(ubWxODy;c08}~r+w`I9gA3@@o=|b+oQrwJ+ne3T}!9m}SnbOA}hKACVi-nX!<tSa}o00QG@r;D9jb~0|xX$Q1-"
    "$nP<BQ}2gZ3?DH3Zs~$fU>HG)2fT#d^#_$$tosq^v%55=$m=7(Kl<ChvJzZ8-"
    "24IHu`2;Hu`2aZS>8q*_(3i(E9A$w!A6lWbY@QlRboZPJV9V)X(j_WT=g2vnPgzMsk|o4QHneQRqPmDi8oW*bu`CC47*<l+aY}V`"
    "{cu>-npXa~8BHo?A5^=j-O<yhTBc=Pk=iJil)~&RNvOc)`B2$McqHIG%5dj|-"
    "A%I9^;4A6+nDd|Z;NeDPv7(zsh|r>%2}5Q7dRKo2;~;6e%{cz}TfOoCClXF6LSkrmcR&I)T$=243ltu|iVGoK_{ZM-"
    "PIb}p{3^J&pix5Z0!^J(c=d|HxdeDRV*$BdWcsB*mgAU-WiwC;HMHhT=L-"
    "`luG5^4~F2Jj&V8eUL=1P?HffJrc_HZ65ZZba4+IjNxIWjiVrFWW{&ys~8mu56ouD_3UVirpEAS7d6rVv%;@6-"
    "#6qujql66}kHnuQbHKRk<?|ugZazcvUvb<JF1m(KY`t7xGYsDD)r&6$pSGY=~in5<bXaN@yzgQ5Q5LGUd<nan-"
    ")`#jEndTzxYiSM98MylOYt<5k&^TKzO1*DTy{yk>WJ;x)PZ5wA(|vUp8$9LFx~C_b)9<g0k?Mt}ISR|H3fz1?%<p$t*zK?*7m06W"
    "+a!wMyQkinGDRPLiL-9}{EmgnQzgZa2-@!Mk;Z<n^TNCfekMNEp<?Bi9uX6IMpKk8#PK2?vOYzPSIr)p}YLh7O#YDfyNyz%-"
    "=HJ<C3TjSC(w`Qbc5+T&JrN#k`w<NSsytN}8b8FWNa_BdetCGs7h6*T}LX+akHcskuM!Ypz*f_e}8j-"
    "1SUeDS(ww|?R`BUPpOY2!%c4Ir<`m&z2WuMpLE&IF{Z^>rpwq;oje&k+#ygeaCY)eeFczaQdAO@(be0xKT*!Ipb`bXoChcZN=2Pv"
    "pP0PJ8x3@eoIK?YMoQ@M}2{2ZzE{ME;8i_02sTL9#E+hVH4+oxXWM!&^eL6pJc$&;0<8!DyF8NXwBiQ^r+0~PPwS+Co<w_dkvA9d"
    "s1Md@|BE7I$B7o^wiwx!qY)}`0&9(q9-{e5Cb2pn7>K?4W~R8F;2m{e7=orlwhVt49=?JNuBT8~ZEYdtxW_1y#OIW80_?O`9-"
    "<6X-Q67S05cuziB?d_Nsdlou7-qXdg3s{L4dvX&z-"
    "g^`;_MY@}h(x)G_g=DR@Ou2MSSJZJ2tfn*kOK`bs6c`T7)Zb*7?qn=Q`2m+Udzc)8@m{vG~;`=Npg0l_xPGq`qSHR>MBn1d=d9ZD"
    "Q;Z;unx9wmy6>41?yn@^1Wt%NrHkbSqIyf)nHv>?8p0?+2elxaWg0Ypl+(AMk=Eosz?ei+j@QJ*83<t7SmIz^%yaP9(8S5pOg_(m"
    "lI~O3mM9Ysb^zg59MqbyMif_!YC#wpsecjH;nzOLe;&h+7>jqeZ9VHecc5-"
    "MgNNRrMm0@)pxBg)f?8A>NobXsy|p?s>=>gy(@jGE{S5}gGp)n133*8ALvfrfqwHinDgT8`8#<|9?B4f9;BcG0kDG&F|1I+2N_HW"
    "O*KCD=N*r%_1Kg=*T#d)(Wrr(t@4A?CzgiOA0iIciV%BCA>#3IHrSqT*Fov4<iqK24hM%th<&9H>3J4aDL#;2=!2_lggt-"
    "b(LKv!$rELTq(4g>oE8b`FD2xEW8>GQS#u-"
    "vz_Mk=2bO_5K9G@lC@IF`1KsmG9Mh4hd$Wi7QaoIck$Je14VLFQ4IyxFfdma45KuR@QeRS2*=A0!gb%KZnt4E*+17fwqwa83A`jH"
    "<<#}k4K;lE`M~AX4>td}siw-S1S9~P9dM*O1v*;*u0C+fO&g^(VfdT;Prdn#GGU`dHsJb-"
    "=OSL8)kC4T#J&)?ykZ=A}!#$AvX<6>nf#>A;0`8%5+@MPKleoJgW8~;58*0seExV_AE_tGwTYUX_2k!o+<$v8WY#wDJrFq23-"
    ";`|c-c&ycn}zM2nx5Bs{yOT8WO{z|nmxefhc)Jb<Znx2*V0XU^jw5JQVQF3jANNm9ouc5`1svk3db^|a>0S!OX0X}FNNc-"
    "y%bI)%u{@#OYsw3iW4r@)qSETNKdkdZ*p!JLk={&ph5{CY+wNd3J_GER9x1K^jhh7tZ*`-"
    "6Q*8SnD^$)Mo#RCWqe{uJL8k*>>0KJf12VR=DFmN%BA#{lHxo(wV03bsl|MZT_jW2fllA71D#n+=lD!QCdOye*^^kk{yfLkMn%*?"
    "@sv!VNpWS{CB2|KEu0eT@vOgD>^wfZmN9UqW1ul1W1ul7bC<@SY#aEQW+<2<DU4#00?MjR&$7>s3RUaWuUD3_IT?iGhJ0yk>{usn"
    "SZMROVbKm^7bq3+^7?65i2AtEvfk6Uv)<Ft1zkfIbmtPCEIyx;razyOraxbmra#XfPU`pbNg)qqh(ZriP=Ns0!G;)CDB*()ri7+)"
    "A9ZfoD+}{HAJ5m!$MZkt<GEeaiO)B^18e@rbypB&@ObiM<?04YsdL6(Sh~RYV#hm_=6?Wk4<vtEmOH&byx1z_9xBD{M#aUscP1@|"
    "^}IA>dhvI$TL?K^3epYNi(4D67cyKgB$#%5c_hR2a$kn)rG#OQFD2$|d?^_v;>%m_5S#z;!=XR{098{d)lm^uB!!o4!t_$)qE*<0"
    "I>+pl1$5r%yS%f}cPUeaOF6iFX^B4KOPR!7joDlD%ChpsS9VD*zC1Nsu6D(itESj;C5b-"
    "bYY8<JUyq9|*P~*~^@Ml8&0jb<c_>2^dXRz&1i%h9#IQmMA7n5kG?n|PlkQ$w&*b@dWf=$J>rM0VddYmewo9t<wY-"
    "<EkIctwi)<BNpPP@@4fF9@k91$FkJmTZlWRF|4TlOPfUtoD5ioFoK<(6<)L3=9_w|%&cY5oMM3#+j^my2f1Q3Xu*;viBoR^3zi&A"
    "(#d9tj+^rHW!aCX_3nswKD{@SyeE7r4`vT@#Ax1QD9$g1;Gb5Iav@ObiM<?8xMsdFYZ53{F*hH}VDe_XAlKVmm`3L*PTLDG3-"
    "fHq}-Hs#Jm^TGyb^IisMQwL~MPc}9sY<Ap~yp3_Qojujl?=KD<6+p0n0ReSWEA>%RQb)-"
    "~9ZBy}Gz({DdVZzWC#$BuoP}}I^2fz3OKTOkcI++LlG9KvF`*?Uw6bX}dq(`71y>pMPz9w^Fl8piRo*OvrJBX{qn6y=X<bS`YDpg"
    "CxTP!3mfYKoTX)&RHADXXt*eCcDVZ`UEh(pLJES)oTIYrBFjTI4Aml!K=Ecthm;6y#%JkCTm7YsET#k}n`IJ3klCv+^Dt+y8B>m0"
    "Km7YtflgvI@s^{cbk8daKC*;;ru*A2rQ+T^%!_LL^bpmhKY}nmq<1P04na8M%dZ>cZDVQ>o;>tEldTrSHDr}aKQqAJt94?x!8+I;"
    "Ut{ZlDx>t3#Cc{o+`o?$LGVJb-<n?`bEHjV0tL(v!L4Tg?P@n*Ss;QLfsE8_(!pk;cdYO8=SNQo)r(b=t0?g}KcQ4kn?nkX>-"
    "OpRky8E!6b#IAX<NFosS@#x@D8Bz=w%l8Y`uP4-Y`JfUE%zH@%l(PiLcn1ve-"
    "c~nAG1eHa!!Lfc_>2^dXRz&1i%h9#IQmMA7n5kG?n|PlgvI@hUWQrFUOQ0Wcl)7A?o9YIrH&B?&mx#nvW0D=HtVx`S>8m%^xJjPW"
    "&(_K0fH|=wV-dJQp7y8sg(aHZs*<&P_un4`ql#4^mKp0NBBX7*;6ZgAAsGrg9&3I^8GBp*$ZS#K*@O@lm!D9;d}e3sE0GT5|aKQ8"
    "r~CFU`ltH}moF-HQq4ZwfjfSipdQ%Bhzssf~(~I;v^Uf!xzB#m!0geAe(B&k`9dewN5!@rz!Ve$jJV&&_OPFn@aBDxr7^rbr4)iY"
    "eO;>7Bmk^P+Z0y&h^kf9+N;6V|O>rmb7O$R+3(Ie+kG>1g8@i?0*ESU%zS)pEGSFLKiKMI!3QuVd2wFF(@$FW=JsuX;q})r(-"
    "}H@Opp7G$6Rc(_4^7El<Wg9{>95{jxF(-%R%OicT8R#&fb9{5!*%f2?urB}-r6ThySORu})lEt5n-{gY#o8%dZ-"
    "*k!ldM_@$>Or12$xji#=}Y|WIvXg>U$Zzxh(QMupa&dga3O^eI=CQ$C84O=GTmk9m+5Fua`pJ_$p%^5(*4A3iH`CnTfuL#75pZ5F"
    "Wd4P+?G4CZ8=)s)~(>Sq^*eC?_yv3LhNhbihb>Sv9I0D#!K_<bLtR=Cgh+55%7Z!HNc<(2_9e|B`{UHsM{L-"
    "G9%7&@qN!+e7C4~@%!O_#!KT_9!s96TF782A<pg(32O22VO{MbV|Fd)<EeX=$C4+?3Q6w~f4mk687d{jjfYQ5w-"
    "bNLoYX}ob>rbvubO;HQs?+n;y%VMZYks8^WZ<@piwu~QX`d74HZyyQfS$>O7F*h{1mm-aH+OpTz{U+xc<z%mPc~F@VEz(KP}6h-"
    "lF|1?5w)O(J$+lyixc0Zllh{k;Sm=x5J*C?Pd2c&n1sktz@K>5{?6(WX}cl=bW%Usp$CfK>neoVo29ZI*VQ`DgW@&KYvv6gkev52"
    "eC6z2-#Z-()HesM11SW=h4op7Y8Z_-"
    "tAPm=aNUtN=a`sc9sgI^p%q0UR9k9dsTHLCuiKzz;vAhc~y0e<yF<u<#R^^({=8>fKEA$;TFuUX6mFi>Y)b8PD(A?Ug-_b&RSu6r"
    "KVD{Zp(WebYxqqBVl7YZSNe5|6RpB%yY>jl}i~YB?aqb_sqou#<(x<FpIzXb`SGh@<>@J>HXHuN1>F#Qc@U%me(f!nz0|^uh|l3U"
    "EISwmpoEdO8N!Z=@v>EDkbHAgD~9F7&Bj+-"
    "T@VlpC^*PE&1l|Ngrw6yDJ1AE(Oj@;!Dy%#$PS(42R$H?uq1Y%Qks>X7Y7hNM0*P?nc7bw-"
    "=Vj{~+}BU79le>;2U!q#P+nIUvX5Q*mf~%I<tchwlgSPfh%V(!D*pf4pET{*tZxr!-"
    "~y2fX{IkTUfHUhDbmTf8eLOeOSm+?D&yUCWyqcjc~m_riYsyO;Lf>B<Sy?v4Gbc6C5^pX67y`{u<n$!RM03+X5Ugbgf+fPn)9YNy"
    "_$#>(5huT;D9TKLXhzwOCc<9%<IrcBR?z6<9>sY4lmp>)=N*Rx-``~2m}cfB-"
    "a`se$*UPw7mj?#6?@8c|G&e5Fj<I<GrU*_+^cWdg<!GP=*4*0u;zsDBXGPs<PV9LAyj;?U6k^LT@bKA}pL>WAuJXua%f2yPW){p+"
    "5|L_0({{gh3<d^"
)

_font = None
_cmap = None
_strikes = {}


def bitmap(ch, ppem):
    name = _cmap.get(ord(ch))
    if name is None:
        return None
    g = _font["EBDT"].strikeData[_strikes[ppem]].get(name)
    return g.data if g is not None else None


def load_font(path):
    """フォントを開き、埋め込みビットマップの有無を確認する。"""
    try:
        from fontTools.ttLib import TTCollection, TTFont
    except ImportError:
        sys.exit("エラー: fonttools が必要です。 pip install fonttools を実行してください。")
    try:
        with open(path, "rb") as f:
            magic = f.read(4)
        if magic == b"ttcf":
            font = TTCollection(str(path)).fonts[0]
        else:
            font = TTFont(str(path))
    except Exception as e:
        sys.exit(f"エラー: フォントファイルを開けませんでした: {path} ({e})")
    if "EBDT" not in font or "EBLC" not in font:
        sys.exit(
            f"エラー: {path} には埋め込みビットマップ（EBDT）がありません。\n"
            "この生成器はフォント内のビットマップ字形をそのまま使うため、"
            "アウトラインのみのフォント（メイリオ、游ゴシック等）では生成できません。\n"
            "MSゴシック（msgothic.ttc）やMS明朝（msmincho.ttc）など、"
            "埋め込みビットマップ入りのフォントを指定してください。")
    strikes = {s.bitmapSizeTable.ppemX: i for i, s in enumerate(font["EBLC"].strikes)}
    if 8 not in strikes or 16 not in strikes:
        sys.exit(
            f"エラー: {path} の埋め込みビットマップに 8ppem / 16ppem の"
            f"ストライクがありません（あるのは {sorted(strikes)} ppem）。\n"
            "MSゴシック（msgothic.ttc）を指定してください。")
    return font, strikes


def find_font():
    candidates = []
    windir = os.environ.get("WINDIR") or os.environ.get("SystemRoot")
    if windir:
        candidates.append(Path(windir) / "Fonts" / "msgothic.ttc")
    candidates.append(Path(r"C:\Windows\Fonts\msgothic.ttc"))
    candidates.append(Path.cwd() / "msgothic.ttc")
    candidates.append(Path(__file__).resolve().parent / "msgothic.ttc")
    for c in candidates:
        if c.is_file():
            return c
    sys.exit(
        "エラー: msgothic.ttc が見つかりませんでした。\n"
        "探した場所: " + " / ".join(str(c) for c in candidates) + "\n"
        "フォントファイルを引数で指定してください: "
        "python mz2500_font.py <msgothic.ttcのパス>")


def generate(font_path, out_dir):
    global _font, _cmap, _strikes
    _font, _strikes = load_font(font_path)
    _cmap = _font.getBestCmap()
    if bitmap("●", 16) is None:
        sys.exit("エラー: このフォントには欠字用 ● の16ppemビットマップがありません。"
                 "MSゴシック（msgothic.ttc）を指定してください。")
    OUT = Path(out_dir)
    OUT.mkdir(parents=True, exist_ok=True)
    print(f"font: {font_path}")
    print(f"output: {OUT.resolve()}")
    FALLBACK16 = {'\\': '＼', '〜': '～', '−': '－', '¢': '￠', '£': '￡', '¬': '￢'}
    def glyph16(ch):
        """16x16 1bpp, row pairs -> left half then right half."""
        d = bitmap(ch, 16)
        if (d is None or len(d) != 32) and ch in FALLBACK16:
            d = bitmap(FALLBACK16[ch], 16)
        if d is None or len(d) != 32: return None
        return bytes(d[y*2] for y in range(16)) + bytes(d[y*2+1] for y in range(16))

    # --- KANJI.ROM ---
    segs = json.loads(zlib.decompress(base64.b85decode(SEGMENTS_B85)))
    rom = bytearray(0x40000)
    placed = missing = 0; missing_list = []
    for s in segs:
        base = s['base']; ku = base//100; ten0 = base % 100
        for col_s, ch in s['chars'].items():
            if ch is None: continue
            ten = ten0 + int(col_s)
            if ku <= 8:   addr = ((ku-1)*96 + ten) * 32
            elif ku <= 47: addr = 0x8000 + ((ku-16)*96 + ten) * 32
            else:          addr = 0x20000 + ((ku-48)*96 + ten) * 32
            g = glyph16(ch)
            if g is None:
                missing += 1; missing_list.append(f"{ku:02d}{ten:02d} {ch}")
                rom[addr:addr+32] = glyph16('●')
            else:
                rom[addr:addr+32] = g; placed += 1

    # --- ANK area inside KANJI.ROM (0x6000, 32-byte slots per code) ---
    # slot bytes 0-15: ANK 16-line (8x16), 16-23: ANK 8-line, 24-31: MZ-2000 CG 8x8.
    # Code assignments follow the MZ-2500 ANK / MZ-2000 CG layout (placement
    # reference only; glyphs are generated from MS Gothic embedded bitmaps,
    # full-width sources downsampled by OR-ing adjacent pixel pairs).
    # A1-DF = JIS X 0201 half-width katakana (U+FF61..U+FF9F), NOT Latin-1.
    def ank16(ch):
        d = bitmap(ch, 16)
        if d is None: return None
        if len(d) == 16: return bytes(d)
        if len(d) == 32:  # full-width 16x16 -> 8x16 by OR-ing horizontal pairs
            out = bytearray(16)
            for y in range(16):
                row = d[y*2]*256 + d[y*2+1]
                for x in range(8):
                    if row >> (14-2*x) & 0b11: out[y] |= 1 << (7-x)
            return bytes(out)
        return None

    def ank8(ch):
        d = bitmap(ch, 8)
        if d is not None and len(d) == 8: return bytes(d)
        d16 = ank16(ch)
        if d16 is None: return None
        return bytes(d16[y*2] | d16[y*2+1] for y in range(8))

    def invert(b):
        return bytes(x ^ 0xFF for x in b)

    def lower_block(rows16):
        """Procedural lower block, rows16 = filled rows of 16 (ANK 80-87)."""
        return bytes([0]* (16-rows16) + [0xFF]*rows16)

    def left_block(cols):
        """Procedural left block, cols = filled columns of 8 (ANK 88-8E)."""
        return bytes([0xFF << (8-cols) & 0xFF]*16)

    # --- procedural box-drawing / block glyphs (sheep power) ---
    # Lines run edge-to-edge at a fixed centre so neighbouring cells connect:
    # 8-wide cell centre x=3, 8-high centre y=3, 16-high centre y=7.
    # Thick arms are 2px, double arms are two 1px lines 3px apart.
    BOX_ARMS = {  # char: (up, down, left, right, style) style 0=thin 1=thick 2=double
     '─':(0,0,1,1,0),'│':(1,1,0,0,0),'┌':(0,1,0,1,0),'┐':(0,1,1,0,0),
     '└':(1,0,0,1,0),'┘':(1,0,1,0,0),'├':(1,1,0,1,0),'┤':(1,1,1,0,0),
     '┬':(0,1,1,1,0),'┴':(1,0,1,1,0),'┼':(1,1,1,1,0),
     '━':(0,0,1,1,1),'┃':(1,1,0,0,1),'┏':(0,1,0,1,1),'┓':(0,1,1,0,1),
     '┗':(1,0,0,1,1),'┛':(1,0,1,0,1),'┣':(1,1,0,1,1),'┫':(1,1,1,0,1),
     '┳':(0,1,1,1,1),'┻':(1,0,1,1,1),'╋':(1,1,1,1,1),
     '═':(0,0,1,1,2),'║':(1,1,0,0,2),'╬':(1,1,1,1,2),
     '╪':(1,1,1,1,3),'╫':(1,1,1,1,4),'╡':(1,1,1,0,4),
    }
    def _grid(w, h): return [[0]*w for _ in range(h)]
    def _pack(g): return bytes(sum(bit << (7-x) for x, bit in enumerate(row)) for row in g)
    def proc_box(ch, w=8, h=8):
        """Procedural box/block/shade glyph, or None if ch is not one."""
        if ch in BOX_ARMS:
            up, dn, lf, rt, style = BOX_ARMS[ch]
            g = _grid(w, h); cx, cy = w//2-1, h//2-1
            def vlines(style_v):
                if style_v == 1: return [cx, cx+1]
                if style_v == 2: return [cx-1, cx+2]
                return [cx]
            def hlines(style_h):
                if style_h == 1: return [cy, cy+1]
                if style_h == 2: return [cy-1, cy+2]
                return [cy]
            # style 3 = double horizontal + single vertical, 4 = single horiz + double vert
            sv = 2 if style == 4 else (0 if style == 3 else style)
            sh = 2 if style == 3 else (0 if style == 4 else style)
            for x in vlines(sv):
                if up:
                    for y in range(cy+1): g[y][x] = 1
                if dn:
                    for y in range(cy, h): g[y][x] = 1
            for y in hlines(sh):
                if lf:
                    for x in range(cx+1): g[y][x] = 1
                if rt:
                    for x in range(cx, w): g[y][x] = 1
            # double-line junctions: clear the crossing interior like real box fonts
            if style == 2:
                for y in (cy, cy+1):
                    for x in (cx, cx+1): g[y][x] = 0
            return _pack(g)
        if ch in '▀▄█▌▐':
            g = _grid(w, h)
            for y in range(h):
                for x in range(w):
                    g[y][x] = int(ch == '█' or (ch == '▀' and y < h//2) or
                                  (ch == '▄' and y >= h//2) or (ch == '▌' and x < w//2) or
                                  (ch == '▐' and x >= w//2))
            return _pack(g)
        if ch in '░▒▓':
            g = _grid(w, h)
            for y in range(h):
                for x in range(w):
                    if ch == '░': g[y][x] = int(x % 2 == 0 and y % 2 == 0)
                    elif ch == '▒': g[y][x] = int((x+y) % 2 == 0)
                    else: g[y][x] = int(not (x % 2 == 1 and y % 2 == 1))
            return _pack(g)
        return None

    def round_corner(kind):
        """Procedural rounded corner 8x16 (ANK 9C-9F); kind 0=TL 1=TR 2=BL 3=BR."""
        g = [[0]*8 for _ in range(16)]
        for y in range(16):
            for x in range(8):
                # quarter ellipse arc, centre at the inner corner
                cx = 7 if kind in (0, 2) else 0
                cy = 15 if kind in (0, 1) else 0
                v = ((x-cx)/7)**2 + ((y-cy)/15)**2
                if 0.72 < v <= 1.0: g[y][x] = 1
        return bytes(sum(bit << (7-x) for x, bit in enumerate(row)) for row in g)

    # MZ-2000 CG (slot+24) graphic codes 80-A0
    CG_GRAPHIC = {
     0x80:'║',0x81:'↓',0x82:'↑',0x83:'→',0x84:'←',0x85:'♠',0x86:'♥',0x87:'♦',
     0x88:'♣',0x89:'├',0x8A:'┬',0x8B:'┼',0x8C:'╬',0x8D:'╪',0x8E:'═',0x8F:'╫',
     0x90:'━',0x91:'¥',0x92:'∪',0x93:'●',0x94:'○',0x95:'┐',0x96:'┘',0x97:'┌',
     0x98:'└',0x99:'┤',0x9A:'│',0x9B:'┴',0x9C:'─',0x9D:'┬',0x9E:'┼',0x9F:'╡',
     0xA0:'●',  # JIS X 0201 undefined code (ANK side is blank); keep explicit ●
    }
    # ANK (slot+0/+16) graphic codes 90-9B and E0-FE
    ANK_GRAPHIC = {
     0x90:'├',0x91:'┬',0x92:'┼',0x93:'┤',0x94:'─',0x95:'┴',0x96:'┌',0x97:'┐',
     0x98:'└',0x99:'┘',0x9A:'∩',0x9B:'∪',
     0xE0:'═',0xE1:'╬',0xE2:'▲',0xE3:'▼',0xE4:'♠',0xE5:'♥',0xE6:'♦',0xE7:'♣',
     0xE8:'●',0xE9:'○',0xEA:'△',0xEB:'▽',0xEC:'◆',0xED:'◇',0xEE:'■',0xEF:'□',
     0xF0:'×',0xF1:'円',0xF2:'年',0xF3:'月',0xF4:'日',0xF5:'時',0xF6:'分',0xF7:'秒',
     0xF8:'千',0xF9:'市',0xFA:'区',0xFB:'町',0xFC:'村',0xFD:'人',0xFE:'▒',
    }
    # MZ-2000 CG E0-FF: inverted Z, A-O, 0-9, P-T, then pi
    CG_E = {0xE0:'Z'}
    for i, ch in enumerate("ABCDEFGHIJKLMNO"): CG_E[0xE1+i] = ch
    for i, ch in enumerate("0123456789"): CG_E[0xF0+i] = ch
    for i, ch in enumerate("PQRST"): CG_E[0xFA+i] = ch

    ank_placed = 0; ank_missing = []
    for code in range(256):
        slot = 0x6000 + code*32
        # character for this code, per sub-area
        if 0x20 <= code <= 0x7E:
            ch_ank = ch_cg = chr(code)
        elif 0xA1 <= code <= 0xDF:
            ch_ank = ch_cg = chr(0xFF61 + code - 0xA1)  # half-width katakana
        else:
            ch_ank = ANK_GRAPHIC.get(code)
            ch_cg = CG_GRAPHIC.get(code) or CG_E.get(code)
        # ANK 16-line + 8-line
        g16 = None
        if 0x80 <= code <= 0x87: g16 = lower_block((code-0x80+1)*2)
        elif 0x88 <= code <= 0x8E: g16 = left_block(code-0x88+1)
        elif code == 0x8F: g16 = proc_box('┼', 8, 16)
        elif 0x9C <= code <= 0x9F: g16 = round_corner(code-0x9C)
        elif ch_ank: g16 = proc_box(ch_ank, 8, 16) or ank16(ch_ank)
        if g16:
            rom[slot:slot+16] = g16
            rom[slot+16:slot+24] = bytes(g16[y*2] | g16[y*2+1] for y in range(8))
            ank_placed += 1
        elif code >= 0x80 and code not in (0xA0, 0xFF):
            ank_missing.append(f"ANK {code:02X} {ch_ank}")
            dot = ank16('●')
            if dot:
                rom[slot:slot+16] = dot
                rom[slot+16:slot+24] = bytes(dot[y*2] | dot[y*2+1] for y in range(8))
        # MZ-2000 CG 8x8
        g8 = None
        if code in CG_E:
            base = ank8(CG_E[code])
            g8 = invert(base) if base else None
        elif code == 0xFF:
            g8 = ank8('π')
        elif ch_cg:
            g8 = proc_box(ch_cg, 8, 8) or ank8(ch_cg)
        if g8:
            rom[slot+24:slot+32] = g8
        elif code >= 0x80:
            ank_missing.append(f"CG {code:02X} {ch_cg}")
            dot = ank8('●')
            if dot: rom[slot+24:slot+32] = dot
    print(f"ank placed={ank_placed} missing={ank_missing}")
    # --- remaining holes: ANK control codes, ku84 fragments, ku85-90 halfwidth ---
    # Identification only (remaining-holes.md); glyphs generated, never copied.
    CTRL_ABBR = ["NL","SH","SX","EX","ET","EQ","AK","BL","BS","HT","LF","HM",
                 "CL","CR","SO","SI","DE","D1","D2","D3","D4","NK","SN","EB",
                 "CN","EM","SB","EC"]
    def _stack2(abbr):
        """Two letters stacked, each 8x8 from ank16 vertical OR pairs."""
        out = bytearray(16)
        for i, ch in enumerate(abbr):
            g = ank16(ch) or ank16('●')
            for y in range(8): out[i*8+y] = g[y*2] | g[y*2+1]
        return bytes(out)
    def _big_small(abbr):
        """8x8: first letter full, second as 4x4 subscript at bottom right."""
        out = bytearray(ank8(abbr[0]) or ank8('●'))
        g = ank8(abbr[1]) or ank8('●')
        for y in range(4):
            bits = 0
            for x in range(4):
                if (g[y*2] | g[y*2+1]) >> (6-2*x) & 0b11: bits |= 1 << (3-x)
            out[4+y] |= bits
        return bytes(out)
    def _hourglass(h):
        g = _grid(8, h)
        for y in range(h):
            w = abs(y - (h-1)/2) / ((h-1)/2)  # 1 at ends, 0 at centre
            x0 = round(3.5 - 3*w); x1 = round(3.5 + 3*w)
            g[y][x0] = g[y][x1] = 1
            if y in (0, h-1):
                for x in range(x0, x1+1): g[y][x] = 1
        return _pack(g)
    for code, abbr in enumerate(CTRL_ABBR):
        slot = 0x6000 + code*32
        rom[slot:slot+16] = _stack2(abbr)
        rom[slot+16:slot+24] = _big_small(abbr)
    for code, ch in [(0x1C,'←'),(0x1D,'→'),(0x1E,'↑'),(0x1F,'↓')]:
        slot = 0x6000 + code*32
        rom[slot:slot+16] = ank16(ch) or ank16('●')
        rom[slot+16:slot+24] = ank8(ch) or ank8('●')
    slot = 0x6000 + 0x7F*32
    rom[slot:slot+16] = _hourglass(16)
    rom[slot+16:slot+24] = _hourglass(8)
    # MZ-2000 CG control graphics (stock fills only 01-06, 1E, 1F, 7F here)
    for code, ch in [(1,'↓'),(2,'↑'),(3,'←'),(4,'→'),(5,'H'),(6,'G')]:
        rom[0x6000+code*32+24:0x6000+code*32+32] = ank8(ch) or ank8('●')
    rom[0x6000+0x1E*32+24:0x6000+0x1E*32+32] = proc_box('█')
    rom[0x6000+0x1F*32+24:0x6000+0x1F*32+32] = proc_box('▒')
    rom[0x6000+0x7F*32+24:0x6000+0x7F*32+32] = ank8('↩') or _hourglass(8)

    def _frag(kind):
        """ku84 ten64-81: procedural line/arc fragments, 16x16 left+right halves."""
        g = [[0]*16 for _ in range(16)]
        base = 3 + (kind % 6) * 2
        for x in range(16):
            if kind < 6:   y = base + (x-8)*(x-8)//16          # shallow arc
            elif kind < 12: y = base + (8-abs(x-8))//3          # peak
            else:          y = base + x//4 - 2                  # slope
            if 0 <= y < 16: g[y][x] = 1
            if kind % 3 == 0 and 0 <= y+1 < 16: g[y+1][x] = 1   # double-ish
        if kind in (9, 15):
            for y in range(4, 13): g[y][8] = 1                  # vertical stub
        left = bytes(sum(g[y][x] << (7-x) for x in range(8)) for y in range(16))
        right = bytes(sum(g[y][8+x] << (7-x) for x in range(8)) for y in range(16))
        return left + right
    for i in range(18):
        addr = 0x20000 + ((84-48)*96 + 64 + i) * 32
        rom[addr:addr+32] = _frag(i)

    # ku85-90 halfwidth set (left half 8x16 only, right half blank).
    # ku85 hiragana+ASCII, ku86 ASCII+T.61 A1-BF, ku87 T.61 diacritics/specials
    # + Latin Extended-A precomposed (sequence order approximate, see
    # remaining-holes.md), ku88-89 precomposed cont. + symbols, ku90 symbols
    # + subscript-style a-z. '\0' = blank slot (stock blank).
    _ext_a = ''.join(chr(c) for c in range(0x101, 0x180))  # ā..ſ
    KU85_90 = {
     85: '\0'*6 + 'をぁぃぅぇぉゃゅょっ' + '\0' +
         'あいうえおかきくけこさしすせそたちつてとなにぬねのはひふへほまみむめもやゆよらりるれろわん' +
         '\0\0\0' + ''.join(chr(c) for c in range(0x21, 0x40)),
     86: '@ABCDEFGHIJKLMNOPQRSTUVWXYZ[¥]^_`abcdefghijklmnopqrstuvwxyz{|}~' +
         '\0\0¡¢£$¥#§¤\0\0«\0\0\0\0°±²³×μ¶·÷\0\0»¼½¾¿',
     87: '\0`´ˆ˜¯˘˙¨\0¸˛˝ˇˍ˝' + '\0'*16 +
         'ΩÆÐªĦ\0ĲĿŁØŒºÞŦŊŉĸæđðħıĳŀłøœßþŧŋ' + '\0\0' + _ext_a[:31],
     88: _ext_a[31:94] + '\0\0' + _ext_a[94:125],
     89: _ext_a[125:] + '●' * 28 + '\0\0\\‘℞ƒ¬¬¦' + '\0'*27 +
         ';?→←↑↓○●─╱\\~‖|…‘’“”()[]{}〈〉《》「',
     90: '《》「」『』[]+-±×<>~‖|…‘’“”()[]{}〈〉《》' + '\0' +
         'abcdefghijklmnopqrstuvwxyz',
    }
    ku85_placed = ku85_dot = 0
    for ku, table in KU85_90.items():
        assert len(table) == 96 or (ku == 90 and len(table) == 59), (ku, len(table))
        for ten, ch in enumerate(table):
            if ch == '\0': continue
            addr = 0x20000 + ((ku-48)*96 + ten) * 32
            if addr + 32 > 0x40000: break
            if ku == 90 and ten >= 33:  # subscript-style a-z: shift down
                g = ank16(ch)
                g = bytes(6) + g[:10] if g else None
            else:
                g = ank16(ch)
            if g is None:
                g = ank16('●'); ku85_dot += 1
            rom[addr:addr+16] = g; rom[addr+16:addr+32] = bytes(16)
            ku85_placed += 1
    print(f"ku85-90 placed={ku85_placed} dot={ku85_dot}")
    (OUT/"KANJI.ROM").write_bytes(rom)


    # --- KANJI2.ROM (MZ-1R13, 128KB): non-kanji pattern = 17+(ku-1)*96+(ten-1);
    #     level-1 pattern = 1024+(ku-16)*96+ten (measured on stock ROM:
    #     ku16-1 亜 at pattern 1025, ku47-51 腕 at pattern 4051, i.e. the
    #     level-1 area is aligned to pattern 1024, not packed after ku8);
    #     glyph stored as row pairs (left byte, right byte) x16 ---
    rom2 = bytearray(0x20000); placed2 = 0
    for s in segs:
        base = s['base']; ku = base//100; ten0 = base % 100
        if ku > 47: continue
        for col_s, ch in s['chars'].items():
            if ch is None: continue
            ten = ten0 + int(col_s)
            pat = (17 + (ku-1)*96 + (ten-1)) if ku <= 8 else (1024 + (ku-16)*96 + ten)
            d = bitmap(ch, 16)
            if (d is None or len(d) != 32) and ch in FALLBACK16: d = bitmap(FALLBACK16[ch], 16)
            if d is None or len(d) != 32: d = bitmap('●', 16)
            rom2[pat*32:pat*32+32] = d; placed2 += 1
    # --- KANJI2 remaining holes: stock-only patterns (identification only) ---
    # Exact/near template identification vs MS Gothic repertoire: NEC-style
    # symbols, roman/circled numerals, filler kanji at ku boundaries and the
    # ku47 ten52-95 additional kanji. 'pat:codepointhex' pairs.
    K2_EXTRA = "16:3231,111:25cf,112:3232,234:2030,235:ffe2,236:2235,237:2252,238:2261,239:25cf,240:25cf,267:25cf,268:25cf,269:3012,270:33cd,271:2121,272:2116,299:25cf,300:2192,301:2190,302:2191,303:2193,304:25cf,395:25cf,400:25cf,487:338e,488:338f,489:33c4,496:25cf,521:339c,522:339d,523:339e,524:25cf,525:33a1,526:25cf,527:25cf,553:2160,554:2161,555:2162,556:2163,557:2164,558:2165,559:2166,560:2167,561:2168,562:2169,563:2160,564:2161,565:2162,566:2163,567:2164,568:2165,569:2166,570:2167,571:2168,572:2169,573:25cf,574:25cf,575:25cf,576:25cf,577:2460,578:2461,579:2462,580:2463,581:2464,582:2465,583:2466,584:2467,585:2468,586:2469,592:3239,1024:842c,1119:8129,1120:7912,1215:6fa4,1216:7693,1311:689d,1312:8fea,1407:6689,1408:8606,1503:7c11,1504:7199,1599:86ef,1600:5dbd,1695:4f91,1791:668e,1792:665f,1887:79a7,1888:7092,1983:8eac,1984:6867,2079:7b67,2080:748b,2175:6ff1,2176:8944,2271:6667,2272:8ac4,2367:6d38,2368:783a,2463:7980,2464:5ee3,2559:908a,2560:8e2a,2655:69ae,2656:5d14,2751:9435,2752:8f1b,2847:5c39,2848:6e15,2943:65db,2944:4e9f,3039:846d,3040:7f50,3135:81e7,3136:7c17,3231:59dc,3232:6ffe,3327:84fc,3328:594e,3423:6636,3424:9ece,3519:90a8,3520:524c,3615:655e,3616:6668,3711:7cc0,3712:570b,3807:7e8a,3808:8d73,3903:771e,3904:737a,3999:66e0,4000:9410,4052:91fc,4053:25cf,4054:891c,4055:9846,4056:8d99,4057:5dcc,4058:4f76,4059:613f,4060:7bc1,4061:664f,4062:7c4f,4063:9f4b,4064:9348,4065:4ff6,4066:9e92,4067:5be6,4068:66b9,4069:5bd4,4070:6ed3,4071:9288,4072:760d,4073:6641,4074:91c9,4075:6042,4076:5b5a,4077:5c91,4078:96cd,4079:5700,4080:7d72,4081:9211,4082:8737,4083:965e,4084:7e90,4085:58fd,4086:60b3,4087:9786,4088:7e88,4089:84dc,4090:6961,4091:5dcd,4092:932e,4093:80d6,4094:7fd4,4095:7b8b,1696:7c54"
    for pair in K2_EXTRA.split(','):
        pat_s, cp_s = pair.split(':')
        pat = int(pat_s); ch = chr(int(cp_s, 16))
        d = bitmap(ch, 16)
        if (d is None or len(d) != 32) and ch in FALLBACK16: d = bitmap(FALLBACK16[ch], 16)
        if d is None or len(d) != 32: d = bitmap('●', 16)
        rom2[pat*32:pat*32+32] = d; placed2 += 1
    # Unidentified head patterns and unit abbreviations (composed small letters)
    for pat in (2, 3, 4, 15, 495):
        rom2[pat*32:pat*32+32] = bitmap('●', 16); placed2 += 1
    K2_UNITS = {388:'lb',389:'ha',390:'oz',391:'yd',392:'ft',393:'in',394:'mb',
                396:'ms',397:'us',398:'ns',399:'ps',490:'ml',491:'dl',492:'kl',
                493:'Hz',494:'HP'}
    for pat, unit in K2_UNITS.items():
        out = bytearray(32)
        for i, ch in enumerate(unit):
            g = ank8(ch) or ank8('●')
            for y in range(8):
                out[(4+y)*2+i] = g[y]
        rom2[pat*32:pat*32+32] = bytes(out); placed2 += 1
    # ku8 ten32-94: fullwidth ASCII
    for i, ch in enumerate('@ABCDEFGHIJKLMNOPQRSTUVWXYZ[\\]^_`abcdefghijklmnopqrstuvwxyz{|}~'):
        pat = 720 + i
        fw = chr(0xFF01 + ord(ch) - 0x21) if ch != '\\' else '￥'
        d = bitmap(fw, 16)
        if d is None or len(d) != 32: d = bitmap('●', 16)
        rom2[pat*32:pat*32+32] = d; placed2 += 1
    print(f"kanji2 placed with extras={placed2}")
    (OUT/"KANJI2.ROM").write_bytes(rom2)
    print(f"kanji2 placed={placed2}")

    # --- FONT.ROM (display-code order, from charset table image) ---
    # codes 01-1A letters, 21-29 digits 1-9, 2F digit 0 (per table image; verify)
    def glyph8(ch):
        ch = {'「':'｢','」':'｣','、':'､'}.get(ch, ch)
        d = bitmap(ch, 8)  # kana: exact 8x8
        if d is not None and len(d) == 8: return d
        d = bitmap(ch, 16)  # halfwidth 8x16 -> OR vertical pairs (prototype quality)
        if d is not None and len(d) == 16:
            return bytes(d[y*2] | d[y*2+1] for y in range(8))
        return None

    font_rom = bytearray(4096); fplaced = 0; fmissing = []
    # kana order in charset table: columns 9-D rows 0-F (set0 katakana / set1 hiragana)
    kata = "チコソシイハキクニマノリモミラ" "セタストカナヒテサンッロケ「アャ" "ワヌフアウエオヤユヨホヘレメルネ" "ム」ィュヲ、ゥョ゜ェッ゛ォー"
    hira = "ちこそしいはきくにまのりもみら" "せたすとかなひてさんっろけ「あや" "わぬふあうえおやゆよほへれめるね" "む」ぃゅを、ぅょ゜ぇっ゛ぉー"
    for charset in (0, 1):
        base = charset*2048
        letters = "ABCDEFGHIJKLMNOPQRSTUVWXYZ" if charset == 0 else "abcdefghijklmnopqrstuvwxyz"
        for i, ch in enumerate(letters):
            g = glyph8(ch)
            if g: font_rom[base+(1+i)*8:base+(1+i)*8+8] = g; fplaced += 1
            else: fmissing.append(ch)
        for i, ch in enumerate("123456789"):
            g = glyph8(ch)
            if g: font_rom[base+(0x21+i)*8:base+(0x21+i)*8+8] = g; fplaced += 1
        g = glyph8('0')  # digit 0 is code 20 in the charset table; 2F is comma
        if g: font_rom[base+0x20*8:base+0x20*8+8] = g; fplaced += 1
        g = glyph8(',')
        if g: font_rom[base+0x2F*8:base+0x2F*8+8] = g; fplaced += 1
        kana = kata if charset == 0 else hira
        for i, ch in enumerate(kana):
            code = 0x81 + i if i < 15 else 0x90 + (i-15)  # columns 8(row1-15),9,A,B
            if code > 0xDF: break
            g = glyph8(ch)
            if g: font_rom[base+code*8:base+code*8+8] = g; fplaced += 1
            else: fmissing.append(ch)

    # --- symbols / graphic columns (transcribed from charset table image) ---
    def glyph8_full(ch):
        d = bitmap(ch, 16)
        if d is None or len(d) != 32: return None
        out = bytearray(8)
        for y in range(8):
            for x in range(8):
                bits = 0
                for dy in (0,1):
                    row = d[(y*2+dy)*2:(y*2+dy)*2+2]
                    bits |= (row[x//4] >> (7-(x*2)%8)) & 1
                    bits |= (row[x//4] >> (6-(x*2)%8)) & 1
                if bits: out[y] |= 1 << (7-x)
        return bytes(out)

    SYMBOLS = {0x2A:'-',0x2B:'=',0x2C:';',0x2D:'/',0x2E:'.',
     0x40:'→',0x41:'♠',0x44:'◆',0x45:'←',0x46:'♣',0x47:'●',0x48:'○',0x49:'?',0x4F:':',
     0x50:'↑',0x51:'<',0x52:'[',0x53:'♥',0x54:']',0x55:'@',0x57:'>',0x59:'\\',
     0x60:'π',0x61:'!',0x62:'"',0x63:'#',0x64:'$',0x65:'%',0x66:'&',0x67:"'",0x68:'(',0x69:')',0x6A:'+',0x6B:'*',0x6D:'×',
     0x80:'↓',0xCF:'☺',
     0xD0:'日',0xD1:'月',0xD2:'火',0xD3:'水',0xD4:'木',0xD5:'金',0xD6:'土',0xD7:'生',0xD8:'年',0xD9:'時',0xDA:'分',0xDB:'秒',0xDC:'円',0xDD:'¥',0xDE:'£'}
    # --- FONT.ROM graphic codes: procedural box/block/shade (placement per
    # charset table; glyphs designed here, lines edge-to-edge so cells connect) ---
    def _h(y, x0=0, x1=7):
        g = _grid(8, 8)
        for x in range(x0, x1+1): g[y][x] = 1
        return _pack(g)
    def _v(x, y0=0, y1=7):
        g = _grid(8, 8)
        for y in range(y0, y1+1): g[y][x] = 1
        return _pack(g)
    def _or(*gs):
        return bytes(__import__('functools').reduce(int.__or__, col) for col in zip(*gs))
    def _rect(x0, y0, x1, y1):
        g = _grid(8, 8)
        for y in range(y0, y1+1):
            for x in range(x0, x1+1): g[y][x] = 1
        return _pack(g)
    def _tri(kind):  # right triangles filling a corner
        g = _grid(8, 8)
        for y in range(8):
            for x in range(8):
                g[y][x] = int({'◥': x >= y, '◣': x <= y, '◢': x + y >= 7, '◤': x + y <= 7}[kind])
        return _pack(g)
    def _arc(cx, cy):  # quarter arc, centre (cx,cy), radius ~3.5
        g = _grid(8, 8)
        for y in range(8):
            for x in range(8):
                if 9 <= (x-cx)**2 + (y-cy)**2 <= 16: g[y][x] = 1
        return _pack(g)
    def _quad(mask):  # F1-FF: 3x3 blocks, mask TL=1 TR=2 BL=4 BR=8, 1px gaps
        parts = []
        if mask & 1: parts.append(_rect(1, 1, 3, 3))
        if mask & 2: parts.append(_rect(5, 1, 7, 3))
        if mask & 4: parts.append(_rect(1, 5, 3, 7))
        if mask & 8: parts.append(_rect(5, 5, 7, 7))
        return _or(*parts) if parts else bytes(8)

    def _pts(points):
        g = _grid(8, 8)
        for x, y in points: g[y][x] = 1
        return _pack(g)
    def _line(x0, y0, x1, y1):
        n = max(abs(x1-x0), abs(y1-y0), 1)
        return _pts([(round(x0+(x1-x0)*i/n), round(y0+(y1-y0)*i/n)) for i in range(n+1)])
    def _arrow(direction):
        # own 8x8 arrow design; inverted codes below invert this generated glyph
        if direction == 'down':
            return _or(_v(3, 0, 5), _v(4, 0, 5), _line(1, 3, 3, 6), _line(6, 3, 4, 6))
        if direction == 'up':
            return _or(_v(3, 2, 7), _v(4, 2, 7), _line(1, 4, 3, 1), _line(6, 4, 4, 1))
        if direction == 'right':
            return _or(_h(3, 0, 5), _h(4, 0, 5), _line(4, 1, 6, 3), _line(4, 6, 6, 4))
        return _or(_h(3, 2, 7), _h(4, 2, 7), _line(3, 1, 1, 3), _line(3, 6, 1, 4))
    def _face():
        g = _grid(8, 8)
        for y in range(8):
            for x in range(8):
                if (x-3.5)**2 + (y-3.5)**2 <= 14: g[y][x] = 1
        for x, y in [(2,2),(5,2),(3,5),(4,5)]: g[y][x] = 0
        return _pack(g)
    def _ufo():
        return _or(_rect(2,1,5,1), _rect(1,2,6,2), _rect(0,3,7,3),
                   _pts([(1,4),(6,4),(2,5),(5,5),(1,6),(6,6)]))

    GRAPHIC8 = {
     # centre junctions (arms to all edges, centre x=4,y=4)
     0x1B: _or(_h(4), _v(4)),                    # ┼
     0x1C: _or(_h(4), _v(4, 4, 7)),              # ┬
     0x1D: _or(_h(4), _v(4, 0, 4)),              # ┴
     0x1E: _or(_h(4, 0, 4), _v(4)),              # ┤
     0x1F: _or(_h(4, 4, 7), _v(4)),              # ├
     # offset line segments / blocks (30-3F)
     0x30: _h(1), 0x31: _v(1), 0x32: _or(_v(0), _h(7)), 0x33: _or(_v(7), _h(7)),
     0x34: _h(3), 0x35: _v(3), 0x36: _rect(0, 0, 7, 1), 0x37: _rect(0, 0, 1, 7),
     0x38: _h(5), 0x39: _v(5), 0x3A: _rect(0, 4, 7, 7), 0x3B: _rect(4, 0, 7, 7),
     0x3C: _h(7), 0x3D: _v(7), 0x3E: _rect(0, 6, 7, 7), 0x3F: _rect(6, 0, 7, 7),
     # triangles / full block / outline / arcs (42,43,4A-4E,56)
     0x42: _tri('◥'), 0x43: _rect(0, 0, 7, 7),
     0x4A: _or(_h(0), _h(7), _v(0), _v(7)),      # □ outline
     0x4B: _arc(4, 4), 0x4C: _arc(3, 4),
     0x4D: _tri('◣'), 0x4E: _tri('◢'), 0x56: _tri('◤'),
     # shades / quadrants / lower junctions (58,5A-5F,6C,6E,6F)
     0x58: bytes([0b10100000, 0b01010000]*4),     # ▒ left half
     0x5A: proc_box('▒'),                          # checker
     0x5B: _or(_rect(0, 0, 3, 3), _rect(4, 4, 7, 7)),
     0x5C: _arc(4, 4), 0x5D: _arc(3, 4),
     0x5E: _or(_h(4, 4, 7), _v(4, 0, 7)),         # ├ lower
     0x5F: _or(_h(4), _v(4, 4, 7)),               # ┬ lower
     0x6C: _or(_rect(4, 0, 7, 3), _rect(0, 4, 3, 7)),
     0x6E: _arc(4, 3), 0x6F: _arc(3, 3),
     # edge lines / corners / diagonals / blocks (70-7F)
     0x70: _h(0), 0x71: _v(0), 0x72: _or(_h(0), _v(0)), 0x73: _or(_h(0), _v(7)),
     0x74: _h(2), 0x75: _v(2),
     0x76: _pack([[int(x == 7-y) for x in range(8)] for y in range(8)]),  # ╱
     0x77: _pack([[int(x == y) for x in range(8)] for y in range(8)]),    # ╲
     0x78: _h(4), 0x79: _v(4), 0x7A: _rect(0, 0, 7, 3), 0x7B: _rect(0, 0, 3, 7),
     0x7C: _h(6), 0x7D: _v(6), 0x7E: _rect(0, 5, 7, 7), 0x7F: _rect(5, 0, 7, 7),
     # offset junctions + checker (E0-E2,EF)
     0xE0: _or(_h(6), _v(6)), 0xE1: _or(_h(6, 5, 7), _v(6)), 0xE2: _or(_h(6), _v(6)),
     0xEF: proc_box('▒'),
     # remaining identified codes (placement/shape kind only; own designs)
     0xBF: _h(3, 2, 5),                            # minus
     0xC0: _or(_arrow('down'), _h(7, 1, 6)),       # down arrow to a bar
     0xC1: invert(_arrow('down')), 0xC2: invert(_arrow('up')),
     0xC3: invert(_arrow('right')), 0xC4: invert(_arrow('left')),
     0xC7: _ufo(),                                 # UFO / dome
     0xC8: _or(_v(0), _v(1), _v(6), _v(7), _h(3), _h(4)),       # sideways I-beam
     0xC9: _or(_h(0), _h(1), _h(6), _h(7), _v(3), _v(4)),       # I-beam
     0xCA: _or(_rect(3,0,4,1), _v(3,2,5), _v(4,2,5), _h(3,1,6),
                _line(3,5,1,7), _line(4,5,6,7)),                  # stick figure
     0xCB: _or(_v(0), _v(1), _h(3,0,4), _h(4,0,4),
                _line(5,1,7,3), _line(5,6,7,4)),                  # bar + chevron
     0xCC: _or(_v(6), _v(7), _h(3,3,7), _h(4,3,7),
                _line(2,1,0,3), _line(2,6,0,4)),                  # mirrored
     0xCD: _or(_line(3,4,1,1), _line(4,4,6,1), _v(3,3,5), _v(4,3,5),
                _rect(2,6,5,7)),                                  # sprout on a base
     0xCE: _face(),                                # face
     0xDF: _or(_v(1,0,5), _line(1,5,3,7), _line(3,7,4,3), _line(4,3,6,6)),  # snake
     0xE3: _or(_line(0,5,3,2), _line(3,2,7,5)),    # hill / wave
     0xE4: _or(_line(0,4,2,2), _line(2,2,5,5), _line(5,5,7,3)),  # wave
     0xE5: _or(_h(0), _h(1), _arc(0,4), _arc(7,4)),               # bar + side arcs
     0xE6: _or(_line(0,2,2,5), _line(2,5,4,2), _line(4,2,7,4)),  # wave
     0xE7: _or(_v(0), _line(1,1,3,3), _line(1,6,3,4), _v(5), _h(3,4,7), _h(4,4,7)),
     0xE8: _or(_v(2), _h(3,1,4), _h(4,1,4), _line(6,1,4,3), _line(6,6,4,4)),
     0xE9: _or(_v(0), _v(1), _line(6,0,2,3), _line(2,4,6,7), _rect(4,5,6,7)),
     0xEA: _or(_v(0), _v(1), _line(6,0,2,3), _line(2,4,6,7)),    # K
     0xEB: _or(_v(0), _v(1), _h(0,0,6), _line(5,1,2,3), _line(2,4,6,7)),
     0xEC: _or(_line(0,1,3,3), _line(0,6,3,4), _h(3,3,7), _h(4,3,7)),  # >-
     0xED: _or(_v(1), _v(6), _h(3), _h(4)),        # two bars + crossbar
     0xEE: _or(_line(5,0,2,3), _line(2,3,5,5), _line(5,5,6,7)),  # S curve
    }
    GRAPHIC8[0xC5] = invert(glyph8('H'))  # inverted H
    GRAPHIC8[0xC6] = invert(glyph8('C'))  # inverted C
    for code in range(0xF1, 0x100):
        GRAPHIC8[code] = _quad(code - 0xF0)

    for charset in (0,1):
        base = charset*2048
        for code, g in GRAPHIC8.items():
            font_rom[base+code*8:base+code*8+8] = g; fplaced += 1
        for code, ch in SYMBOLS.items():
            g = glyph8(ch) or glyph8_full(ch)
            if g: font_rom[base+code*8:base+code*8+8] = g; fplaced += 1
        g = glyph8('オ' if charset == 0 else 'お')  # BE: kana, differs per set
        if g: font_rom[base+0xBE*8:base+0xBE*8+8] = g; fplaced += 1
        # remaining graphic codes: black-circle placeholder (blank codes 00/F0 stay blank)
        dot = bytes([0b00111100,0b01111110,0b11111111,0b11111111,0b11111111,0b11111111,0b01111110,0b00111100])
        for code in range(256):
            if code in (0x00, 0xF0): continue
            if font_rom[base+code*8:base+code*8+8] == bytes(8):
                font_rom[base+code*8:base+code*8+8] = dot
    (OUT/"FONT.ROM").write_bytes(font_rom)

    # --- MZ-700 CGROM areas inside KANJI.ROM (4400h: codes 00-7F, 5C00h: 80-FF) ---
    # Display-code mapping measured on the stock ROM set (mz700-dispcode.md);
    # glyphs are our own: MS Gothic 8-dot / procedural, never copied.
    # Most codes share the FONT.ROM charset0 design; overrides below are where
    # the MZ-700 assignment differs (1B-1F, slashed 0, 46, 51/57, 66/67, 6B,
    # and 80-BF hiragana instead of katakana).
    def _diag2(up):
        g = _grid(8, 8)
        for y in range(8):
            for x in range(8):
                d = (x + y) if up else (x - y + 7)
                if d in (3, 4, 10, 11): g[y][x] = 1
        return _pack(g)
    def _asterisk():
        return _or(_v(3), _v(4), _h(3), _h(4),
                   _line(0, 0, 7, 7), _line(7, 0, 0, 7))
    _mz700_hira = ("ちこそしいはきくにまのりもみら"      # 81-8F
                   "せたすとかなひてさんつるけ「ぁゃ"    # 90-9F
                   "わぬふあうえおやゆよほへれめろね"    # A0-AF
                   "む」ぃゅを、ぅょ。")                 # B0-B8
    _mz700_over = {
     0x1B: glyph8('+'), 0x1C: proc_box('└'), 0x1D: proc_box('┘'),
     0x1E: proc_box('┤'), 0x1F: proc_box('┴'),
     0x20: _or(glyph8('0'), _line(6, 1, 1, 6)),       # slashed zero
     0x46: glyph8_full('♯') or glyph8('#'),
     0x51: glyph8_full('〈'), 0x57: glyph8_full('〉'),
     0x66: _diag2(True), 0x67: _diag2(False),          # double diagonals, not &/'
     0x6B: _asterisk(),
     0xB8: glyph8_full('。'), 0xB9: glyph8('.'), 0xBA: glyph8('ぇ'), 0xBB: glyph8('っ'),
     0xBC: glyph8('゛'), 0xBD: glyph8('゜'),
     0xBE: _or(_h(1, 2, 5), _h(6, 2, 5), _v(2, 1, 6), _v(5, 1, 6)),  # small square
     0xBF: glyph8('ぉ'),
    }
    mz700_placed = 0
    for code in range(256):
        if 0x81 <= code <= 0xB7:
            g = glyph8(_mz700_hira[code - 0x81])
        elif code in _mz700_over:
            g = _mz700_over[code]
        else:
            g = bytes(font_rom[code*8:code*8+8])  # FONT.ROM charset0 design
        addr = 0x4400 + code*8 if code < 0x80 else 0x5C00 + (code-0x80)*8
        if g:
            rom[addr:addr+8] = g
            if any(g): mz700_placed += 1
    print(f"mz700 placed={mz700_placed}")
    (OUT/"KANJI.ROM").write_bytes(rom)


    dot = bytes([0b00111100,0b01111110,0b11111111,0b11111111,0b11111111,0b11111111,0b01111110,0b00111100])
    for cs in range(2):
        ph = [f"{c:02X}" for c in range(256)
              if font_rom[cs*2048+c*8:cs*2048+c*8+8] == dot]
        print(f"font set{cs} placeholder {len(ph)}: {' '.join(ph)}")

    for name in ("KANJI.ROM", "KANJI2.ROM", "FONT.ROM"):
        d = (OUT/name).read_bytes()
        print(name, len(d), hashlib.md5(d).hexdigest())
    print(f"kanji placed={placed} missing={missing}")
    print("missing sample:", " ".join(missing_list[:30]))
    print(f"font placed={fplaced} missing={fmissing}")

def main(argv=None):
    ap = argparse.ArgumentParser(
        description="MZ-2500 フォントROM（KANJI.ROM / FONT.ROM / KANJI2.ROM）を"
                    "フォントの埋め込みビットマップから一発生成します。",
        epilog="フォント省略時は C:\\Windows\\Fonts\\msgothic.ttc → "
               "カレント → スクリプト同階層 の順に msgothic.ttc を探します。"
               "依存は fonttools のみです。")
    ap.add_argument("font", nargs="?", default=None,
                    help="フォントファイル（.ttc/.ttf、埋め込みビットマップ入り。"
                         "省略時は msgothic.ttc を自動探索）")
    ap.add_argument("-o", "--out", default=".", metavar="DIR",
                    help="出力ディレクトリ（省略時はカレントディレクトリ）")
    args = ap.parse_args(argv)
    font_path = Path(args.font) if args.font else find_font()
    if args.font and not font_path.is_file():
        sys.exit(f"エラー: フォントファイルが見つかりません: {font_path}")
    generate(font_path, args.out)


if __name__ == "__main__":
    main()
