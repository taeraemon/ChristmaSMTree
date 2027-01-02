% =====================================================================
% devdoc.cls  개발 문서 양식
%
% \xref 접두는 CSM.
% 본문 내용은 ChristmaSMTree.tex 에 두고, 글꼴, 여백, 제목, 표, 머리말 등
% 양식은 모두 이 파일에서 관리한다. 모든 치수는 bp (1/72 inch) 단위다.
%
% 글꼴 (01_Documents/fonts/, 저장소에 올리지 않음. LumaSwarm/01_Documents/fonts 와 같은 파일)
%   Aptos            본문 영문      Microsoft Aptos Fonts
%   NanumSquareOTF   본문 한글      네이버 나눔스퀘어 (R, B, EB)
%   Jost Medium      제목 영문      Futura Md BT 대체 (OFL)
%   Consolas         코드          Windows 기본 글꼴
% =====================================================================
\NeedsTeXFormat{LaTeX2e}
\ProvidesClass{devdoc}[2026/11/18 v1.0 Development document]
\LoadClass[10pt,a4paper,oneside]{report}

% ---------------------------------------------------------------- 패키지
\RequirePackage[a4paper,left=36bp,right=36bp,top=72bp,textheight=708bp,
  headheight=12bp,headsep=26.4bp,footskip=25.9bp]{geometry}
\RequirePackage{fontspec}
\RequirePackage{kotex}
\RequirePackage{xcolor}
\RequirePackage{array,longtable,tabularx,xltabular}
\RequirePackage{enumitem}
\RequirePackage{fancyhdr}
\RequirePackage{lastpage}
\RequirePackage{amsmath,amssymb}
\RequirePackage{siunitx}
\RequirePackage{xr-hyper}
\RequirePackage[hidelinks]{hyperref}

% ---------------------------------------------------------------- 문서 정보
\newcommand\DocId[1]{\gdef\doc@id{#1}}
\newcommand\DocTitle[1]{\gdef\doc@title{#1}}
\newcommand\DocSubtitle[1]{\gdef\doc@subtitle{#1}}
\newcommand\DocOrg[1]{\gdef\doc@org{#1}}
\newcommand\DocClass[1]{\gdef\doc@class{#1}}
\newcommand\DocLanguage[1]{\gdef\doc@language{#1}}
\newcommand\DocDate[1]{\gdef\doc@date{#1}}
\DocId{}\DocTitle{}\DocSubtitle{}\DocOrg{}\DocClass{Internal}
\DocLanguage{한국어 (Korean)}\DocDate{\today}

% ---------------------------------------------------------------- 글꼴
\newcommand\doc@fontpath{fonts/}
\setmainfont{Aptos}[Path=\doc@fontpath,Extension=.ttf,UprightFont=*,
  BoldFont=*-Bold,ItalicFont=*-Italic,BoldItalicFont=*-Bold-Italic]
\setsansfont{Aptos}[Path=\doc@fontpath,Extension=.ttf,UprightFont=*,
  BoldFont=*-Bold,ItalicFont=*-Italic,BoldItalicFont=*-Bold-Italic]
\setmonofont{Consolas}
\setmainhangulfont{NanumSquareR}[Path=\doc@fontpath,Extension=.otf,
  BoldFont=NanumSquareB,ItalicFont=NanumSquareR,BoldItalicFont=NanumSquareB]
\setsanshangulfont{NanumSquareR}[Path=\doc@fontpath,Extension=.otf,
  BoldFont=NanumSquareB,ItalicFont=NanumSquareR,BoldItalicFont=NanumSquareB]
\setmonohangulfont{NanumSquareR}[Path=\doc@fontpath,Extension=.otf]
\newfontfamily\doc@headlatin{Jost-Medium}[Path=\doc@fontpath,Extension=.ttf]
\newhangulfontfamily\doc@headhangul{NanumSquareEB}[Path=\doc@fontpath,Extension=.otf]
\newcommand\doc@headfont{\doc@headlatin\doc@headhangul}

\newcommand\doc@fs[2]{\fontsize{#1}{#2}\selectfont}
\renewcommand\normalsize{\@setfontsize\normalsize{9bp}{13bp}%
  \abovedisplayskip 8bp \belowdisplayskip 8bp
  \abovedisplayshortskip 4bp \belowdisplayshortskip 4bp}
\renewcommand\small{\normalsize}
\renewcommand\footnotesize{\@setfontsize\footnotesize{8bp}{11bp}}
\normalsize

% ---------------------------------------------------------------- 색 (참고 양식과 동일한 회색만 사용)
\definecolor{doc@gray}{HTML}{808080}      % 머리말, CHAPTER
\definecolor{doc@caption}{HTML}{404040}   % 표 제목
\definecolor{doc@rulehead}{rgb}{0.149,0.149,0.149}
\definecolor{doc@rulerow}{rgb}{0.831,0.831,0.831}
\definecolor{doc@codebg}{rgb}{0.949,0.949,0.949}

% ---------------------------------------------------------------- 문단
\setlength\parindent{0pt}
\setlength\parskip{10bp}          % 문단 사이 기준선 간격 23bp
\setlength\topskip{8.4bp}         % 쪽 첫 줄 기준선 80.4bp
\setlength\lineskip{0pt}
\setlength\lineskiplimit{0pt}
\setlength\emergencystretch{2em}
\frenchspacing                     % 마침표 뒤 공백을 일반 공백과 같게
\raggedbottom
\clubpenalty=10000 \widowpenalty=10000

% ---------------------------------------------------------------- 머리말, 꼬리말
\pagestyle{fancy}
\fancyhf{}
\fancyhead[L]{\doc@headlatin\doc@fs{10bp}{12bp}\color{doc@gray}\MakeUppercase{\doc@org}}
\fancyfoot[L]{\normalsize\doc@id}
\fancyfoot[C]{\normalsize\doc@class}
\fancyfoot[R]{\normalsize\thepage\ / \pageref*{LastPage}}
\renewcommand\headrulewidth{0pt}
\fancypagestyle{plain}{}

% ---------------------------------------------------------------- 기준선 배치 도구
% 높이 #1, 깊이 0 인 한 줄 상자. 위아래 간격을 기준선 기준으로 정확히 맞추는 데 쓴다.
\newcommand\doc@line[2]{\hbox to\linewidth{\vrule height #1 depth 0pt width 0pt\smash{#2}\hss}}
\newdimen\doc@pd
\newcommand\doc@setpd{\doc@pd=\prevdepth\ifdim\doc@pd<\z@\doc@pd=\z@\fi}
\newlength\doc@listsep \setlength\doc@listsep{2bp}

% 남은 공간이 #1 보다 작으면 쪽을 넘긴다. (needspace 패키지와 달리 음의 penalty 를
% 넣지 않으므로 절 제목과 표가 서로 다른 쪽으로 갈라지지 않는다.)
\newcommand\doc@needspace[1]{\par
  \begingroup\dimen@=#1\relax
  \dimen@ii=\pagegoal\advance\dimen@ii-\pagetotal
  \ifdim\pagegoal<\maxdimen\ifdim\dimen@>\dimen@ii\vfil\penalty-\@M\fi\fi
  \endgroup}

% ---------------------------------------------------------------- 표지
\newcommand\makecover{%
  \thispagestyle{fancy}%
  \doc@line{24bp}{\bfseries\doc@fs{14bp}{16bp}\doc@id}%                기준선 96
  \nointerlineskip\vskip134bp
  \doc@line{0pt}{\doc@headfont\doc@fs{32bp}{38bp}\doc@title}%          230
  \nointerlineskip\vskip67.6bp
  \doc@line{0pt}{\doc@headfont\doc@fs{16bp}{19bp}\doc@subtitle}%       297.6
  \nointerlineskip\vskip137.4bp
  \doc@line{0pt}{\doc@language}%                                       435
  \nointerlineskip\vskip20bp
  \doc@line{0pt}{\doc@date}%                                           455
  \clearpage}

% ---------------------------------------------------------------- 장
\renewcommand\chapter[1]{%
  \clearpage
  \refstepcounter{chapter}%
  \addcontentsline{toc}{chapter}{\protect\numberline{\thechapter}#1}%
  \doc@line{16bp}{\doc@fs{10bp}{12bp}\color{doc@gray}CHAPTER}%         88
  \nointerlineskip\vskip41.3bp
  \doc@line{0pt}{\doc@headfont\doc@fs{22bp}{26bp}\thechapter\ #1}%     129.3
  \nobreak\prevdepth\z@\vskip11.4bp}

% 번호 없는 장 제목 (목차, 개정 이력)
\newcommand\doc@plainhead[2]{% #1 기준선 위치(쪽 위에서), #2 제목
  \clearpage
  \doc@line{#1}{\doc@headfont\doc@fs{12bp}{14bp}#2}%
  \nobreak\prevdepth\z@}

% ---------------------------------------------------------------- 절
\renewcommand\section[1]{%
  \par
  \ifdim\lastskip=\doc@listsep\removelastskip\fi
  \doc@needspace{130bp}% 절 제목 + 표 제목 + 머리행 + 두 행
  \doc@setpd
  \vskip\dimexpr38.6bp-\doc@pd\relax      % 앞 기준선에서 50.4bp
  \refstepcounter{section}%
  \nointerlineskip
  \doc@line{11.8bp}{\doc@headfont\doc@fs{12bp}{14bp}%
    \hbox to27bp{\thesection\hss}#1}%
  \addcontentsline{toc}{section}{\protect\numberline{\thesection}#1}%
  \nobreak\prevdepth\z@\vskip0.8bp
  \@afterheading}
\renewcommand\subsection[1]{\ClassError{devdoc}{subsection is not used}{}}
\setcounter{secnumdepth}{1}
\setcounter{tocdepth}{1}

% ---------------------------------------------------------------- 목차
\newcommand\doc@tocline[3]{%
  \par\noindent
  {\def\numberline##1{\hbox to#1{##1\hss}}#2}%
  \nobreak\hskip3bp\leaders\hbox{.}\hfill\nobreak\hskip3bp\hbox{#3}\par}
\renewcommand*\l@chapter[2]{\doc@tocline{22bp}{#1}{#2}}
\renewcommand*\l@section[2]{\doc@tocline{43bp}{#1}{#2}}
\renewcommand\tableofcontents{%
  \doc@plainhead{10bp}{TABLE OF CONTENTS}%                             82
  \vskip8.4bp
  \begingroup\doc@fs{10bp}{18bp}\parskip\z@
  \@starttoc{toc}%
  \endgroup
  \clearpage}

% ---------------------------------------------------------------- 표
% 기준: 표 제목 → 머리행 22.6bp, 행 간격 18.4bp, 머리행 아래 0.6bp 선,
%       행 사이 0.35bp 연회색 선, 마지막 행 아래 선 없음, 세로선 없음.
\counterwithout{table}{chapter}
\setlength\tabcolsep{4bp}
\renewcommand\arraystretch{0}
\setlength\extrarowheight{0pt}
\newcommand\doc@rs{\rule{0pt}{13.7bp}}
\newcommand\doc@rd{\rule[-4.3bp]{0pt}{0pt}}
\newcolumntype{L}[1]{>{\raggedright\arraybackslash\doc@rs}p{#1}<{\doc@rd}}
\newcolumntype{Y}{>{\raggedright\arraybackslash\doc@rs}X<{\doc@rd}}
\newcommand\HR{\noalign{\kern-0.2bp{\color{doc@rulehead}\hrule height0.6bp}}}
\newcommand\RR{\noalign{{\color{doc@rulerow}\hrule height0.35bp}\penalty\z@}}% 행 사이 쪽 나눔 허용
\newcommand\hd[1]{\textbf{#1}}

% 번호와 제목이 있는 표: \begin{doctable}{제목}{열 정의} ... \end{doctable}
% 표 번호는 여기서 올리고 longtable 이 다시 올리지 않도록 \LTcaptype 을 비운다.
% \LTcaptype 을 비우면 longtable 이 LT@tables 도 올리지 않아 모든 표가 같은 열 너비 기록
% (\LT@) 을 공유하므로, 표마다 LT@tables 를 직접 올린다.
% 표가 끝난 뒤 \prevdepth 는 0 이 되므로, 마지막 행 깊이 4.3bp 를 \LTpost 에서 뺀다.
% (마지막 행 → 다음 문단 24.9bp, → 다음 절 52.3bp)
\newenvironment{doctable}[2]{%
  \par
  \if@nobreak\else\doc@needspace{95bp}\fi% 절 제목 바로 뒤가 아니면 표 제목 + 머리행 + 두 행
  \vskip12bp
  \refstepcounter{table}%
  \noindent{\color{doc@caption}Table~\thetable\ #1}\par
  \nobreak\prevdepth\z@
  \def\LTcaptype{}\stepcounter{LT@tables}%
  \setlength\LTpre{7.5bp}\setlength\LTpost{-2.4bp}%
  \setlength\LTleft{0pt}\setlength\LTright{0pt}%
  \xltabular{\linewidth}{@{}#2@{}}}
 {\endxltabular}

% 제목 없는 표 (개정 이력)
\newenvironment{plaintable}[1]{%
  \par\nobreak\prevdepth\z@
  \def\LTcaptype{}\stepcounter{LT@tables}%
  \setlength\LTpre{13.7bp}\setlength\LTpost{-2.4bp}%
  \setlength\LTleft{0pt}\setlength\LTright{0pt}%
  \xltabular{\linewidth}{@{}#1@{}}}
 {\endxltabular}

% ---------------------------------------------------------------- 그림
% 기준: 앞 문단 기준선 → 그림 위 12.6bp, 그림 아래 → 그림 제목 기준선 16.4bp,
%       그림 제목 → 다음 문단 23bp. 그림은 본문 폭 그대로 두고 띄우지 않는다.
% 그림 안: 상자 선 0.7bp, 연결선 0.6bp, 버스 1.4bp, 제목 Aptos Bold 6bp, 내용 Aptos 5bp.
% 채움과 선 색은 참고 양식의 그림에 쓰인 색만 쓴다 (글자는 검정).
\RequirePackage{tikz}
\usetikzlibrary{calc,arrows.meta,positioning}
\definecolor{doc@figic}{rgb}{0.910,0.933,0.965}    % 주요 IC 채움
\definecolor{doc@figpwr}{rgb}{0.969,0.933,0.941}   % 전원 채움
\definecolor{doc@figext}{rgb}{0.000,0.267,0.533}   % 외부 연결선
\definecolor{doc@figpwrl}{rgb}{0.733,0.333,0.400}  % 전원선
\definecolor{doc@figtxt}{HTML}{555555}             % 보조 글자
\counterwithout{figure}{chapter}
\newsavebox\doc@figbox
\newenvironment{docfigure}[1]{%
  \par\gdef\doc@figcap{#1}%
  \setbox\doc@figbox\hbox to\linewidth\bgroup\hss}
 {\hss\egroup
  \doc@needspace{\dimexpr\ht\doc@figbox+\dp\doc@figbox+45bp\relax}%
  \doc@setpd\vskip\dimexpr12.25bp-\doc@pd\relax% 상자 선 두께 절반 (0.35bp) 보정
  \nointerlineskip\box\doc@figbox
  \nobreak\prevdepth\z@\vskip-6.95bp
  \refstepcounter{figure}%
  \noindent{\color{doc@caption}Figure~\thefigure\ \doc@figcap}\par}
\tikzset{
  doc/.style={x=1bp,y=1bp,line width=0.6bp,line cap=butt,
    font=\doc@fs{5bp}{6.2bp},>={Stealth[length=3.2bp,width=2.6bp]}},
  box/.style={draw,line width=0.7bp,fill=white,anchor=north west,
    align=left,inner sep=0pt,outer sep=0pt},
  ic/.style={box,fill=doc@figic},
  pwr/.style={box,fill=doc@figpwr},
  frame/.style={draw,line width=0.6bp,anchor=north west,inner sep=0pt},
  bus/.style={line width=1.4bp},
  ext/.style={draw=doc@figext,line width=0.6bp},
  pwrl/.style={draw=doc@figpwrl,line width=0.6bp},
  lbl/.style={inner sep=1bp,align=left,font=\doc@fs{5bp}{6.2bp}},
}
\newcommand\figtitle[2]{{\bfseries\doc@fs{6.8bp}{8bp}#1}\ \ {\doc@fs{5.4bp}{6.6bp}\color{doc@figtxt}#2}}
\newcommand\fignote[1]{{\doc@fs{5bp}{6.2bp}\color{doc@figtxt}#1}}
% 작은 부품 상자: \figpart[스타일]{x,y}{폭}{높이}{이름}{가운데 글자}
\newcommand\figpart[6][box]{%
  \node[#1,minimum width=#3,minimum height=#4,align=center] (#5) at (#2) {#6};}
% 상자: \figbox[스타일]{x,y}{폭}{높이}{이름}{제목}{내용}  (x,y 는 왼쪽 위)
\newcommand\figbox[7][box]{%
  \node[#1,minimum width=#3,minimum height=#4] (#5) at (#2) {};
  \node[anchor=north west,align=left,inner sep=0pt,text width=\dimexpr#3-8bp\relax]
    at ($(#5.north west)+(4bp,-4bp)$)
    {\hyphenpenalty\@M{\bfseries\doc@fs{6bp}{7.4bp}#6}\par\vskip1.2bp #7};}

% ---------------------------------------------------------------- 개정 이력
\newenvironment{revisionhistory}{%
  \doc@plainhead{11.8bp}{REVISION HISTORY}%                            83.8
  \addcontentsline{toc}{chapter}{Revision History}%
  \plaintable{L{75.8bp}L{91.3bp}YL{115bp}}
  \hd{Version} & \hd{Date} & \hd{Comment} & \hd{Author} \\\HR}
 {\endplaintable}

% ---------------------------------------------------------------- 목록
\setlist{topsep=\doc@listsep,partopsep=0pt,parsep=0pt,itemsep=2bp}
\setlist[itemize]{label=•,leftmargin=14.2bp,labelindent=0pt,
  labelwidth=14.2bp,labelsep=0pt,align=left}
\setlist[enumerate]{leftmargin=14.2bp,labelindent=0pt,
  labelwidth=14.2bp,labelsep=0pt,align=left}

% ---------------------------------------------------------------- 본문 도구
% 다른 문서의 절: \xref{HW}{sec:pcb} -> "CSM-HW-001 3" (본문 앞에 \externaldocument[HW-]{CSM-HW-001})
\newcommand\xref[2]{CSM-#1-001 \ref{#1-#2}}
\newcommand\code[1]{{\setlength\fboxsep{0pt}%
  \colorbox{doc@codebg}{\rule[-2.1bp]{0pt}{9.3bp}\doc@fs{8.5bp}{13bp}\ttfamily#1}}}
\newcommand\assumed{(가정)}
\newcommand\tbd{(미정)}
\sisetup{detect-all}

\endinput
