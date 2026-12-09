// Notes : nature de la note (standard / réunion) et aperçu des cartes.
//
// Ajouté le 09/12/2026 avec la note de réunion, qu'Amiin seul crée (outil
// create_meeting_note), et avec le rendu markdown du corps des notes.

import 'package:flutter_test/flutter_test.dart';

import 'package:amiin_app_flutter/services/notes_service.dart';
import 'package:amiin_app_flutter/widgets/note_body.dart';

AmiinNote _note({String? noteType}) => AmiinNote(
      id: 'n1',
      title: 'Réunion budget',
      content: '## Objet\n- Arbitrer le budget 2027',
      tags: const [],
      createdAt: '2026-12-09T09:00:00',
      updatedAt: '2026-12-09T09:00:00',
      noteType: noteType,
    );

void main() {
  group('nature d\'une note', () {
    test('une note sans type est une note standard', () {
      // Les notes enregistrées avant décembre 2026 n'ont pas le champ : elles
      // doivent se relire sans erreur, comme des notes ordinaires.
      final n = _note();
      expect(n.kind, NoteKind.standard);
      expect(n.isMeeting, isFalse);
    });

    test('le type « reunion » est reconnu', () {
      final n = _note(noteType: 'reunion');
      expect(n.kind, NoteKind.reunion);
      expect(n.isMeeting, isTrue);
      expect(n.kind.label, 'Note de réunion');
    });

    test('un type inconnu retombe sur standard', () {
      expect(_note(noteType: 'brouillon').kind, NoteKind.standard);
    });

    test('la nature, le sujet et le rôle survivent à la sérialisation Hive', () {
      final n = AmiinNote(
        id: 'n2',
        title: 'Comité de direction',
        content: '## Votre rôle\n- Rapporter l\'avancement',
        tags: const ['travail'],
        createdAt: '2026-12-09T09:00:00',
        updatedAt: '2026-12-09T09:00:00',
        noteType: 'reunion',
        meetingSubject: 'Point trimestriel',
        meetingRole: 'rapporteur',
      );
      final relu = AmiinNote.fromJson(n.toJson());
      expect(relu.isMeeting, isTrue);
      expect(relu.meetingSubject, 'Point trimestriel');
      expect(relu.meetingRole, 'rapporteur');
    });

    test('le payload de création est standard par défaut', () {
      expect(CreateNotePayload(title: 't', content: 'c').kind,
          NoteKind.standard);
    });
  });

  group('aperçu d\'une note', () {
    test('les marqueurs markdown ne se lisent pas dans la carte', () {
      const brut = '''
## Ce qui reste à faire
- Obtenir **l'accord** du service
- Relire le [dossier](https://example.org)

## Repères utiles
> Code du travail, art. 45
''';
      final apercu = notePreview(brut);
      expect(apercu, isNot(contains('#')));
      expect(apercu, isNot(contains('**')));
      expect(apercu, isNot(contains('>')));
      expect(apercu, isNot(contains('https://')));
      // Les mots, eux, restent — libellé du lien compris.
      expect(apercu, contains('Ce qui reste à faire'));
      expect(apercu, contains("l'accord"));
      expect(apercu, contains('dossier'));
      expect(apercu, contains('art. 45'));
    });

    test('les listes numérotées et les blocs de code sont nettoyés', () {
      final apercu = notePreview('1. Première pièce\n2. Deuxième\n\n```\ncode\n```');
      expect(apercu, contains('Première pièce'));
      expect(apercu, isNot(contains('1.')));
      expect(apercu, isNot(contains('code')));
    });

    test('une note écrite à la main reste intacte', () {
      expect(notePreview('Appeler la CNSS lundi matin.'),
          'Appeler la CNSS lundi matin.');
    });

    test('un contenu vide donne un aperçu vide', () {
      expect(notePreview(''), '');
      expect(notePreview('   \n\n  '), '');
    });
  });
}
