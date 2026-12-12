# latexmk-Konfiguration (wird von VS Code/LaTeX Workshop und der GitHub Action genutzt)
$pdf_mode = 1;            # pdflatex

# Alle Ausgaben (PDF und Hilfsdateien) landen im Ordner output/
$out_dir = 'output';
$aux_dir = 'output';
$bibtex_use = 2;          # biber ausführen, .bbl beim Aufräumen löschen
$pdflatex = 'pdflatex -interaction=nonstopmode -file-line-error -synctex=1 %O %S';

# Abkürzungsverzeichnis und Glossar (glossaries) mit makeindex erzeugen.
# Funktioniert ohne das Perl-Skript makeglossaries, also auch unter MiKTeX.
add_cus_dep('acn', 'acr', 0, 'makeindex_acn');
sub makeindex_acn {
    my ($base) = @_;
    return system("makeindex -s \"$base.ist\" -t \"$base.alg\" -o \"$base.acr\" \"$base.acn\"");
}
add_cus_dep('glo', 'gls', 0, 'makeindex_glo');
sub makeindex_glo {
    my ($base) = @_;
    return system("makeindex -s \"$base.ist\" -t \"$base.glg\" -o \"$base.gls\" \"$base.glo\"");
}
push @generated_exts, 'acn', 'acr', 'alg', 'glo', 'gls', 'glg', 'ist', 'xdy', 'atoc', 'lol';
