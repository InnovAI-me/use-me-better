% ieeeaccess_local.cls
% -----------------------------------------------------------------------------
% Drop-in, locally buildable approximation of the IEEE Access journal layout.
% This is NOT the official IEEE Access template (that template, distributed
% from the IEEE Access "Prepare Your Article" page, bundles proprietary
% artwork/branding and must be used for the final production files and
% camera-ready PDF). This wrapper only uses the public IEEEtran class
% (journal mode, CTAN) and re-implements the handful of author-facing macros
% (\address, \authorrefmark, \corresp, \tfootnote, \doi, \history,
% IEEEaccesskeywords) that an IEEE Access manuscript source conventionally
% uses, so the \emph{same} .tex source compiles here for drafting/review and
% needs only a documentclass swap when dropped into the official template.
% -----------------------------------------------------------------------------
\NeedsTeXFormat{LaTeX2e}
\ProvidesClass{ieeeaccess_local}[2026/12/01 Local IEEE-Access-style wrapper around IEEEtran]

\LoadClass[journal,10pt]{IEEEtran}

\RequirePackage{amsmath}
\RequirePackage{graphicx}
\RequirePackage{url}

% ---- deferred front-matter footnotes (address / corresponding author / misc)
\newcommand{\@ieeefrontfootnotes}{}
\newcommand{\@addto@ieeefrontfootnotes}[1]{%
  \expandafter\gdef\expandafter\@ieeefrontfootnotes\expandafter{\@ieeefrontfootnotes#1\par}%
}

\newcounter{ieeeaddress}
\newcommand{\authorrefmark}[1]{\textsuperscript{#1}}
\newcommand{\address}[2][]{%
  \stepcounter{ieeeaddress}%
  \@addto@ieeefrontfootnotes{\textsuperscript{\ifx\\#1\\\theieeeaddress\else#1\fi}#2}%
}
\newcommand{\corresp}[1]{\@addto@ieeefrontfootnotes{#1}}
\newcommand{\tfootnote}[1]{\@addto@ieeefrontfootnotes{#1}}

% ---- Digital Object Identifier / review-history line printed under the title
% Left empty for initial submission; IEEE Access populates these during production.
\newcommand{\accessdoi}[1]{\gdef\@accessdoi{#1}}
\newcommand{\accesshistory}[1]{\gdef\@accesshistory{#1}}
\gdef\@accessdoi{}
\gdef\@accesshistory{}
% Back-compat aliases matching the official template's macro names.
\newcommand{\doi}[1]{\accessdoi{#1}}
\newcommand{\history}[1]{\accesshistory{#1}}

\let\accessorigmaketitle\maketitle
\renewcommand{\maketitle}{%
  \accessorigmaketitle
  {\raggedright\footnotesize
  \ifx\@accesshistory\@empty\else\par\noindent\@accesshistory\par\fi
  \ifx\@accessdoi\@empty\else\noindent Digital Object Identifier \@accessdoi\par\fi
  \@ieeefrontfootnotes}%
  \normalsize
}

% ---- Index Terms block with the official template's heading style
\newenvironment{IEEEaccesskeywords}%
  {\par\noindent\textbf{INDEX TERMS}\quad}%
  {\par}

\endinput
