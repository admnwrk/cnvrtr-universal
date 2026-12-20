// Spalten je Zeile: Schlüssel, de, en, fr, es, it. %s sind Platzhalter in fester Reihenfolge.
const STRING_TABLE = `
settings|Einstellungen|Settings|Réglages|Ajustes|Impostazioni
done|Fertig|Done|Terminé|Listo|Fine
mergeToggle|PDFs zusammenführen|Merge PDFs|Fusionner des PDF|Combinar PDF|Unisci PDF
open|Öffnen|Open|Ouvrir|Abrir|Apri
reveal|Im Ordner zeigen|Show in folder|Afficher dans le dossier|Mostrar en la carpeta|Mostra nella cartella
pick|Dateien wählen|Choose files|Choisir des fichiers|Elegir archivos|Scegli file
paste|Aus Zwischenablage|From clipboard|Depuis le presse-papiers|Desde el portapapeles|Dagli appunti
cancel|Abbrechen|Cancel|Annuler|Cancelar|Annulla
dropTitle|Dateien hier ablegen|Drop files here|Déposez les fichiers ici|Suelte los archivos aquí|Trascina qui i file
dropSub|PDF, PNG, JPG, TIFF, BMP. Einfügen mit Strg/⌘+V|PDF, PNG, JPG, TIFF, BMP. Paste with Ctrl/⌘+V|PDF, PNG, JPG, TIFF, BMP. Coller avec Ctrl/⌘+V|PDF, PNG, JPG, TIFF, BMP. Pegar con Ctrl/⌘+V|PDF, PNG, JPG, TIFF, BMP. Incolla con Ctrl/⌘+V
mergeDropTitle|PDFs zum Zusammenführen ablegen|Drop PDFs to merge|Déposez les PDF à fusionner|Suelte los PDF que quiere combinar|Trascina i PDF da unire
mergeDropSub|Die Reihenfolge der Dateien bestimmt die Seitenfolge|File order sets the page order|L’ordre des fichiers détermine celui des pages|El orden de los archivos fija el de las páginas|L’ordine dei file determina quello delle pagine
ready|Bereit|Ready|Prêt|Listo|Pronto
failed|Fehler|Error|Erreur|Error|Errore
cancelled|Abgebrochen|Cancelled|Annulé|Cancelado|Annullato
loadingFile|Datei wird geladen …|Loading file …|Chargement du fichier …|Cargando archivo …|Caricamento del file …
stageText|Text wird gelesen: Seite %s von %s|Reading text: page %s of %s|Lecture du texte : page %s sur %s|Leyendo texto: página %s de %s|Lettura del testo: pagina %s di %s
stageOcr|Texterkennung: Seite %s von %s|Recognizing text: page %s of %s|Reconnaissance : page %s sur %s|Reconociendo texto: página %s de %s|Riconoscimento: pagina %s di %s
stageBuild|Dokument wird geschrieben …|Writing document …|Écriture du document …|Escribiendo documento …|Scrittura del documento …
doneOne|Fertig: %s|Done: %s|Terminé : %s|Listo: %s|Fatto: %s
doneMany|Fertig: %s Dokumente|Done: %s documents|Terminé : %s documents|Listo: %s documentos|Fatto: %s documenti
batchTitle|Mehrere Dateien|Several files|Plusieurs fichiers|Varios archivos|Più file
batchText|%s Dateien ausgewählt. Wie soll umgewandelt werden?|%s files selected. How should they be converted?|%s fichiers sélectionnés. Comment les convertir ?|%s archivos seleccionados. ¿Cómo convertirlos?|%s file selezionati. Come convertirli?
batchMerge|Ein Dokument|One document|Un document|Un documento|Un documento
batchSeparate|Je ein Dokument|One each|Un par fichier|Uno por archivo|Uno per file
mergeTitle|PDFs zusammenführen|Merge PDFs|Fusionner des PDF|Combinar PDF|Unisci PDF
mergeText|%s PDFs. Text erkennen oder nur als PDF speichern?|%s PDFs. Recognize text or just save as PDF?|%s PDF. Reconnaître le texte ou seulement enregistrer en PDF ?|%s PDF. ¿Reconocer el texto o solo guardar como PDF?|%s PDF. Riconoscere il testo o salvare solo come PDF?
mergeRecognize|Erkennen|Recognize|Reconnaître|Reconocer|Riconosci
mergeSave|Als PDF speichern|Save as PDF|Enregistrer en PDF|Guardar como PDF|Salva come PDF
mergedName|Zusammengefuehrt|Merged|Fusionne|Combinado|Unito
chooseFolder|Zielordner wählen|Choose destination folder|Choisir le dossier de destination|Elegir carpeta de destino|Scegli la cartella di destinazione
filterAll|PDF oder Bild|PDF or image|PDF ou image|PDF o imagen|PDF o immagine
filterPdf|PDF|PDF|PDF|PDF|PDF
errNoContent|Im Dokument wurde kein Text erkannt.|No text was recognized in the document.|Aucun texte reconnu dans le document.|No se reconoció texto en el documento.|Nessun testo riconosciuto nel documento.
errUnsupported|Dieser Dateityp wird nicht unterstützt.|This file type is not supported.|Ce type de fichier n’est pas pris en charge.|Este tipo de archivo no es compatible.|Questo tipo di file non è supportato.
errMergeOnlyPdf|Zusammenführen geht nur mit PDFs.|Only PDFs can be merged.|Seuls les PDF peuvent être fusionnés.|Solo se pueden combinar PDF.|Si possono unire solo PDF.
errTooLarge|Die Datei ist zu groß oder hat zu viele Seiten (höchstens 1000 Seiten, 120 Megapixel je Seite).|The file is too large or has too many pages (at most 1000 pages, 120 megapixels per page).|Le fichier est trop volumineux ou comporte trop de pages (1000 pages au maximum, 120 mégapixels par page).|El archivo es demasiado grande o tiene demasiadas páginas (máximo 1000 páginas, 120 megapíxeles por página).|Il file è troppo grande o ha troppe pagine (al massimo 1000 pagine, 120 megapixel per pagina).
errChecksum|Die heruntergeladene Sprachdatei ist beschädigt oder wurde verändert und wurde verworfen.|The downloaded language file is damaged or was altered and has been discarded.|Le fichier de langue téléchargé est endommagé ou a été modifié ; il a été supprimé.|El archivo de idioma descargado está dañado o fue alterado y se ha descartado.|Il file di lingua scaricato è danneggiato o è stato alterato ed è stato scartato.
errNoClipboardImage|In der Zwischenablage ist kein Bild.|There is no image on the clipboard.|Le presse-papiers ne contient pas d’image.|No hay ninguna imagen en el portapapeles.|Negli appunti non c’è alcuna immagine.
errClipboard|Zugriff verweigert. Bitte mit Strg/⌘+V einfügen.|Access denied. Please paste with Ctrl/⌘+V.|Accès refusé. Collez avec Ctrl/⌘+V.|Acceso denegado. Pegue con Ctrl/⌘+V.|Accesso negato. Incolla con Ctrl/⌘+V.
tabGeneral|Allgemein|General|Général|General|Generale
tabOutput|Ausgabe|Output|Sortie|Salida|Output
tabText|Text|Text|Texte|Texto|Testo
language|Sprache|Language|Langue|Idioma|Lingua
theme|Erscheinungsbild|Appearance|Apparence|Apariencia|Aspetto
themeSystem|System|System|Système|Sistema|Sistema
themeLight|Hell|Light|Clair|Claro|Chiaro
themeDark|Dunkel|Dark|Sombre|Oscuro|Scuro
autoOpen|Dokument nach dem Umwandeln öffnen|Open document after converting|Ouvrir le document après la conversion|Abrir el documento tras convertir|Apri il documento dopo la conversione
format|Ausgabeformat|Output format|Format de sortie|Formato de salida|Formato di output
quality|Scan-Auflösung|Scan resolution|Résolution de numérisation|Resolución de escaneo|Risoluzione di scansione
qualityDraft|Entwurf (100 dpi)|Draft (100 dpi)|Brouillon (100 dpi)|Borrador (100 ppp)|Bozza (100 dpi)
qualityStandard|Standard (150 dpi)|Standard (150 dpi)|Standard (150 dpi)|Estándar (150 ppp)|Standard (150 dpi)
qualityHigh|Hoch (220 dpi)|High (220 dpi)|Élevée (220 dpi)|Alta (220 ppp)|Alta (220 dpi)
qualityMax|Maximal (300 dpi)|Maximum (300 dpi)|Maximale (300 dpi)|Máxima (300 ppp)|Massima (300 dpi)
pageFormat|Seitenformat|Page format|Format de page|Formato de página|Formato pagina
pageTemplated|Eine Word-Vorlage ist aktiv (Einstellungen → Text). Seitenformat und Ränder kommen bei DOCX aus der Vorlage.|A Word template is active (Settings → Text). For DOCX, page format and margins come from the template.|Un modèle Word est actif (Réglages → Texte). En DOCX, le format de page et les marges viennent du modèle.|Hay una plantilla de Word activa (Ajustes → Texto). En DOCX, el formato de página y los márgenes vienen de la plantilla.|È attivo un modello Word (Impostazioni → Testo). In DOCX formato pagina e margini vengono dal modello.
moreLanguages|Weitere Sprachen laden (%s)|Download more languages (%s)|Télécharger d’autres langues (%s)|Descargar más idiomas (%s)|Scarica altre lingue (%s)
pageAuto|Aus der Quelle übernehmen|Take from source|Reprendre de la source|Tomar del original|Riprendi dall’originale
pageManual|Selbst festlegen|Set manually|Définir manuellement|Definir manualmente|Imposta manualmente
orientation|Ausrichtung|Orientation|Orientation|Orientación|Orientamento
portrait|Hochformat|Portrait|Portrait|Vertical|Verticale
landscape|Querformat|Landscape|Paysage|Horizontal|Orizzontale
saveNext|Neben der Originaldatei speichern|Save next to the original file|Enregistrer à côté du fichier d’origine|Guardar junto al archivo original|Salva accanto al file originale
saveNextOn|Speichert ohne Rückfrage. Vorhandene Dateien bleiben erhalten.|Saves without asking. Existing files are kept.|Enregistre sans demander. Les fichiers existants sont conservés.|Guarda sin preguntar. Los archivos existentes se conservan.|Salva senza chiedere. I file esistenti vengono mantenuti.
saveNextOff|Fragt jedes Mal nach dem Speicherort.|Asks for the location every time.|Demande l’emplacement à chaque fois.|Pregunta la ubicación cada vez.|Chiede ogni volta la posizione.
ocrLanguages|Texterkennung: Sprachen|Text recognition: languages|Reconnaissance : langues|Reconocimiento: idiomas|Riconoscimento: lingue
downloadHint|„Laden“ holt das Sprachpaket einmalig von GitHub. Danach läuft es offline.|“Download” fetches the language pack once from GitHub. After that it works offline.|« Télécharger » récupère une fois le pack sur GitHub. Il fonctionne ensuite hors ligne.|«Descargar» obtiene el paquete una vez desde GitHub. Después funciona sin conexión.|«Scarica» prende il pacchetto una volta da GitHub. Poi funziona offline.
load|Laden|Download|Télécharger|Descargar|Scarica
loading|Lädt …|Loading …|Chargement …|Cargando …|Caricamento …
downloadFailed|Download fehlgeschlagen.|Download failed.|Échec du téléchargement.|Error de descarga.|Download non riuscito.
template|Word-Vorlage|Word template|Modèle Word|Plantilla de Word|Modello Word
noTemplate|Keine Vorlage|No template|Aucun modèle|Sin plantilla|Nessun modello
templateHint|Nur für DOCX. Die Formatvorlagen der Datei bestimmen dann das Aussehen.|DOCX only. The file’s styles then determine the look.|DOCX uniquement. Les styles du fichier définissent alors l’apparence.|Solo DOCX. Los estilos del archivo definen entonces el aspecto.|Solo DOCX. Gli stili del file determinano l’aspetto.
choose|Wählen|Choose|Choisir|Elegir|Scegli
remove|Entfernen|Remove|Retirer|Quitar|Rimuovi
save|Speichern|Save|Enregistrer|Guardar|Salva
typography|Schriften|Fonts|Polices|Fuentes|Caratteri
presetSans|Serifenlos|Sans-serif|Sans empattement|Sin serifa|Senza grazie
fontsHint|Gilt ohne Word-Vorlage, für DOCX, RTF und ODT. Im Dokument steht nur der Name der Schrift: Wer es öffnet, sieht sie nur, wenn sie auch bei ihm installiert ist, sonst setzt Word eine ähnliche ein. Die Liste zeigt die Schriften auf diesem Rechner, Du kannst aber jeden Namen eintippen.|Applies without a Word template, to DOCX, RTF and ODT. The document only stores the font’s name: whoever opens it sees the font only if it is installed on their computer too, otherwise Word uses a similar one. The list shows the fonts on this computer, but you can type any name.|S’applique sans modèle Word, aux formats DOCX, RTF et ODT. Le document ne contient que le nom de la police : celui qui l’ouvre ne la voit que si elle est aussi installée chez lui, sinon Word en utilise une similaire. La liste montre les polices de cet ordinateur, mais vous pouvez saisir n’importe quel nom.|Se aplica sin plantilla de Word, a DOCX, RTF y ODT. El documento solo guarda el nombre de la fuente: quien lo abra solo la verá si también la tiene instalada; si no, Word usa una parecida. La lista muestra las fuentes de este equipo, pero puede escribir cualquier nombre.|Vale senza modello Word, per DOCX, RTF e ODT. Il documento memorizza solo il nome del carattere: chi lo apre lo vede solo se è installato anche sul suo computer, altrimenti Word ne usa uno simile. L’elenco mostra i caratteri di questo computer, ma puoi digitare qualsiasi nome.
fontsTemplated|Eine Word-Vorlage ist aktiv. Schriften, Größen und Fettdruck kommen jetzt aus ihren Formatvorlagen. Die Angaben hier gelten erst wieder ohne Vorlage oder beim Speichern als RTF und ODT.|A Word template is active. Fonts, sizes and bold now come from its styles. The settings here apply again without a template or when saving as RTF and ODT.|Un modèle Word est actif. Polices, tailles et gras proviennent désormais de ses styles. Les réglages ici s’appliquent de nouveau sans modèle ou en RTF et ODT.|Hay una plantilla de Word activa. Fuentes, tamaños y negrita vienen ahora de sus estilos. Estos ajustes vuelven a aplicarse sin plantilla o al guardar como RTF y ODT.|È attivo un modello Word. Caratteri, dimensioni e grassetto vengono ora dai suoi stili. Queste impostazioni valgono di nuovo senza modello o salvando in RTF e ODT.
presetSerif|Serif|Serif|Avec empattement|Con serifa|Con grazie
font|Schrift|Font|Police|Fuente|Carattere
size|Größe|Size|Taille|Tamaño|Dimensione
bold|Fett|Bold|Gras|Negrita|Grassetto
level_h1|H1|H1|H1|H1|H1
level_h2|H2|H2|H2|H2|H2
level_h3|H3|H3|H3|H3|H3
level_h4|H4|H4|H4|H4|H4
level_h5|H5|H5|H5|H5|H5
level_h6|H6|H6|H6|H6|H6
level_body|Fließtext|Body|Corps|Cuerpo|Corpo
level_small|Klein|Small|Petit|Pequeño|Piccolo
lang_deu|Deutsch|German|Allemand|Alemán|Tedesco
lang_eng|Englisch|English|Anglais|Inglés|Inglese
lang_fra|Französisch|French|Français|Francés|Francese
lang_spa|Spanisch|Spanish|Espagnol|Español|Spagnolo
lang_ita|Italienisch|Italian|Italien|Italiano|Italiano
lang_por|Portugiesisch|Portuguese|Portugais|Portugués|Portoghese
lang_nld|Niederländisch|Dutch|Néerlandais|Neerlandés|Olandese
lang_pol|Polnisch|Polish|Polonais|Polaco|Polacco
lang_tur|Türkisch|Turkish|Turc|Turco|Turco
lang_rus|Russisch|Russian|Russe|Ruso|Russo
lang_jpn|Japanisch|Japanese|Japonais|Japonés|Giapponese
lang_chi_sim|Chinesisch (vereinfacht)|Chinese (simplified)|Chinois (simplifié)|Chino (simplificado)|Cinese (semplificato)
lang_ces|Tschechisch|Czech|Tchèque|Checo|Ceco
lang_slk|Slowakisch|Slovak|Slovaque|Eslovaco|Slovacco
lang_dan|Dänisch|Danish|Danois|Danés|Danese
lang_swe|Schwedisch|Swedish|Suédois|Sueco|Svedese
lang_nor|Norwegisch|Norwegian|Norvégien|Noruego|Norvegese
lang_fin|Finnisch|Finnish|Finnois|Finés|Finlandese
lang_hun|Ungarisch|Hungarian|Hongrois|Húngaro|Ungherese
lang_ron|Rumänisch|Romanian|Roumain|Rumano|Rumeno
lang_hrv|Kroatisch|Croatian|Croate|Croata|Croato
lang_slv|Slowenisch|Slovenian|Slovène|Esloveno|Sloveno
lang_cat|Katalanisch|Catalan|Catalan|Catalán|Catalano
lang_ukr|Ukrainisch|Ukrainian|Ukrainien|Ucraniano|Ucraino
lang_bul|Bulgarisch|Bulgarian|Bulgare|Búlgaro|Bulgaro
lang_ell|Griechisch|Greek|Grec|Griego|Greco
lang_lit|Litauisch|Lithuanian|Lituanien|Lituano|Lituano
lang_lav|Lettisch|Latvian|Letton|Letón|Lettone
lang_est|Estnisch|Estonian|Estonien|Estonio|Estone
lang_vie|Vietnamesisch|Vietnamese|Vietnamien|Vietnamita|Vietnamita
lang_kor|Koreanisch|Korean|Coréen|Coreano|Coreano
lang_chi_tra|Chinesisch (traditionell)|Chinese (traditional)|Chinois (traditionnel)|Chino (tradicional)|Cinese (tradizionale)
tabSupport|Unterstützen|Support|Soutenir|Apoyar|Sostieni
supportTitle|Cnvrtr unterstützen|Support Cnvrtr|Soutenir Cnvrtr|Apoyar Cnvrtr|Sostieni Cnvrtr
supportText|Cnvrtr ist kostenlos und ohne Werbung. Mit einer Spende hilfst Du, es weiterzuentwickeln.|Cnvrtr is free and ad-free. A donation helps keep it going.|Cnvrtr est gratuit et sans publicité. Un don aide à le faire évoluer.|Cnvrtr es gratuito y sin anuncios. Una donación ayuda a seguir desarrollándolo.|Cnvrtr è gratuito e senza pubblicità. Una donazione aiuta a svilupparlo.
donate|Jetzt spenden|Donate now|Faire un don|Donar ahora|Dona ora
codeTitle|Spenden- oder Lizenzcode|Supporter or license code|Code de soutien ou de licence|Código de apoyo o de licencia|Codice sostenitore o di licenza
codeHint|Nach einer Spende oder einem Kauf bekommst Du einen Code per Mail. Trage ihn mit der Mailadresse aus dem Kauf ein; er blendet den Hinweis beim Beenden aus und gilt auch für die Mac-App.|After donating or purchasing you receive a code by email. Enter it with the email address used for the purchase; it hides the reminder on quit and also works for the Mac app.|Après un don ou un achat, vous recevez un code par e-mail. Saisissez-le avec l’adresse e-mail de l’achat ; il masque le rappel à la fermeture et vaut aussi pour l’app Mac.|Tras donar o comprar recibes un código por correo. Introdúcelo con el correo de la compra; oculta el aviso al salir y también sirve para la app de Mac.|Dopo una donazione o un acquisto ricevi un codice via e-mail. Inseriscilo con l’e-mail dell’acquisto; nasconde il promemoria all’uscita e vale anche per l’app Mac.
codePlaceholder|Code einfügen|Paste code|Coller le code|Pegar código|Incolla il codice
activate|Aktivieren|Activate|Activer|Activar|Attiva
codeValid|Danke, %s! Code aktiv.|Thank you, %s! Code active.|Merci, %s ! Code actif.|¡Gracias, %s! Código activo.|Grazie, %s! Codice attivo.
codeInvalid|Dieser Code ist ungültig.|This code is not valid.|Ce code n’est pas valide.|Este código no es válido.|Questo codice non è valido.
mailPlaceholder|Mailadresse aus dem Kauf|Email address used for the purchase|Adresse e-mail de l’achat|Correo usado en la compra|E-mail usata per l’acquisto
mailLabel|Mail|Email|E-mail|Correo|E-mail
orderLabel|Bestellnummer|Order number|Numéro de commande|Número de pedido|Numero d’ordine
codeMailMismatch|Die Mailadresse passt nicht zu dieser Lizenz.|The email address does not match this license.|L’adresse e-mail ne correspond pas à cette licence.|El correo no coincide con esta licencia.|L’e-mail non corrisponde a questa licenza.
codeOtherProgram|Diese Lizenz gilt für %s.|This license is for %s.|Cette licence est pour %s.|Esta licencia es para %s.|Questa licenza è per %s.
codeLost|Code verloren? Hier neu anfordern|Lost your code? Request it again|Code perdu ? Le redemander|¿Perdiste el código? Solicítalo de nuevo|Codice perso? Richiedilo di nuovo
codeCopy|Code kopieren|Copy code|Copier le code|Copiar código|Copia codice
codeRemove|Code entfernen|Remove code|Supprimer le code|Quitar código|Rimuovi codice
dispSupporter|Danke für Deine Unterstützung, %s|Thank you for your support, %s|Merci pour votre soutien, %s|Gracias por tu apoyo, %s|Grazie per il tuo supporto, %s
dispPrivate|Lizenziert für %s · Private License|Licensed to %s · Private License|Licence pour %s · Private License|Licenciado a %s · Private License|Licenza a %s · Private License
dispCompany|Lizenziert für %s · Company License · %s Plätze|Licensed to %s · Company License · %s seats|Licence pour %s · Company License · %s postes|Licenciado a %s · Company License · %s puestos|Licenza a %s · Company License · %s postazioni
licenseManaged|Vom Administrator für diesen Rechner installiert.|Installed for this computer by your administrator.|Installée pour cet ordinateur par votre administrateur.|Instalada para este equipo por tu administrador.|Installata per questo computer dal tuo amministratore.
dispEnterprise|Lizenziert für %s · Enterprise Unlimited|Licensed to %s · Enterprise Unlimited|Licence pour %s · Enterprise Unlimited|Licenciado a %s · Enterprise Unlimited|Licenza a %s · Enterprise Unlimited
quitTitle|Gefällt Dir Cnvrtr?|Enjoying Cnvrtr?|Cnvrtr vous plaît ?|¿Te gusta Cnvrtr?|Ti piace Cnvrtr?
quitText|Cnvrtr ist kostenlos und ohne Werbung. Mit einer Spende hilfst Du, es weiterzuentwickeln. In Firmen brauchst Du eine Lizenz. Mit einem Spenden- oder Lizenzcode verschwindet dieser Hinweis.|Cnvrtr is free and ad-free. A donation helps keep it going. Companies need a license. A supporter or license code hides this reminder.|Cnvrtr est gratuit et sans publicité. Un don aide à le faire évoluer. Les entreprises ont besoin d’une licence. Un code de soutien ou de licence masque ce rappel.|Cnvrtr es gratuito y sin anuncios. Una donación ayuda a seguir desarrollándolo. Las empresas necesitan una licencia. Un código de apoyo o de licencia oculta este aviso.|Cnvrtr è gratuito e senza pubblicità. Una donazione aiuta a svilupparlo. Le aziende hanno bisogno di una licenza. Un codice sostenitore o di licenza nasconde questo promemoria.
quitSupport|Unterstützen …|Support …|Soutenir …|Apoyar …|Sostieni …
quitEnterCode|Code eingeben …|Enter code …|Saisir un code …|Introducir código …|Inserisci codice …
quit|Beenden|Quit|Quitter|Salir|Esci
help|Hilfe|Help|Aide|Ayuda|Aiuto
website|Website|Website|Site web|Sitio web|Sito web
sourceCode|Quellcode|Source code|Code source|Código fuente|Codice sorgente
email|E-Mail an adminwerk|Email adminwerk|Écrire à adminwerk|Escribir a adminwerk|Scrivi ad adminwerk
about|Über Cnvrtr|About Cnvrtr|À propos de Cnvrtr|Acerca de Cnvrtr|Informazioni su Cnvrtr
aboutText|Wandelt Bilder und PDFs, auch Scans ohne Textebene, in bearbeitbare Dokumente um. Die Umwandlung läuft vollständig auf diesem Rechner.|Converts images and PDFs, including scans without a text layer, into editable documents. Conversion runs entirely on this computer.|Convertit images et PDF, y compris les numérisations sans couche texte, en documents modifiables. La conversion se fait entièrement sur cet ordinateur.|Convierte imágenes y PDF, incluso escaneos sin capa de texto, en documentos editables. La conversión se hace por completo en este equipo.|Converte immagini e PDF, anche scansioni senza livello di testo, in documenti modificabili. La conversione avviene interamente su questo computer.
components|Verwendete Komponenten|Components used|Composants utilisés|Componentes utilizados|Componenti utilizzati
close|Schließen|Close|Fermer|Cerrar|Chiudi
license|Lizenz|License|Licence|Licencia|Licenza
licenseNote|Freie Software unter der MIT-Lizenz. Die Nutzung erfolgt auf eigenes Risiko, jede Haftung ist ausgeschlossen, soweit das Gesetz es zulässt.|Free software under the MIT License. Use at your own risk; all liability is excluded to the extent permitted by law.|Logiciel libre sous licence MIT. Utilisation à vos risques et périls ; toute responsabilité est exclue dans la mesure permise par la loi.|Software libre bajo la licencia MIT. El uso es bajo su propio riesgo; se excluye toda responsabilidad en la medida en que la ley lo permita.|Software libero con licenza MIT. L'uso è a proprio rischio; ogni responsabilità è esclusa nei limiti consentiti dalla legge.
`;

const STRINGS = { de: {}, en: {}, fr: {}, es: {}, it: {} };
for (const row of STRING_TABLE.trim().split("\n")) {
  const [key, ...values] = row.split("|");
  Object.keys(STRINGS).forEach((language, index) => { STRINGS[language][key] = values[index]; });
}
