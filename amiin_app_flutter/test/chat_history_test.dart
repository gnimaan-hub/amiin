import 'package:flutter_test/flutter_test.dart';
import 'package:amiin_app_flutter/models/chat_message.dart';
import 'package:amiin_app_flutter/services/chat_controller.dart';

ChatMessage _message(String role, String content, [List<AgentAction>? actions]) =>
    ChatMessage(
      id: content,
      role: role,
      content: content,
      timestamp: DateTime(2026, 11, 29),
      actions: actions,
    );

AgentAction _note(String id, {String content = 'texte'}) => AgentAction(
      id: id,
      name: 'create_note',
      input: {'title': 'Passeport', 'content': content},
    );

void main() {
  group('historique envoyé à Amiin', () {
    test('les actions exécutées accompagnent le message d\'Amiin', () {
      final history = ChatController.buildApiHistory([
        _message('user', 'crée une note'),
        _message('agent', 'Je la crée.', [_note('a1')]),
      ]);
      expect(history.first, {'role': 'user', 'content': 'crée une note'});
      expect(history.last['role'], 'assistant');
      expect(history.last['actions'], [
        {
          'name': 'create_note',
          'input': {'title': 'Passeport', 'content': 'texte'},
        }
      ]);
    });

    test('une action non exécutée n\'est pas présentée comme faite', () {
      final history = ChatController.buildApiHistory(
        [
          _message('agent', 'Je la crée.', [_note('echec')])
        ],
        notExecuted: {'echec'},
      );
      expect(history.single.containsKey('actions'), isFalse);
    });

    test('les consultations sont transmises mais pas affichées', () {
      final message = _message('agent', 'Voici ta note.', [
        AgentAction(id: 'l1', name: 'get_notes', input: {}),
        _note('a1'),
      ]);
      final history = ChatController.buildApiHistory([message]);
      expect((history.single['actions'] as List).map((a) => (a as Map)['name']),
          ['get_notes', 'create_note']);
      expect(ChatController.shownActions(message).map((a) => a.name),
          ['create_note']);
    });

    test('textes raccourcis et dix actions au plus', () {
      final history = ChatController.buildApiHistory([
        _message('agent', 'ok', [
          for (var i = 0; i < 12; i++) _note('$i', content: 'x' * 5000),
        ]),
      ]);
      final actions = history.single['actions'] as List;
      expect(actions, hasLength(10));
      expect(((actions.first as Map)['input'] as Map)['content'], hasLength(300));
    });
  });

  group('passe de suivi', () {
    test('chaque appel reçoit un résultat, actions comprises', () {
      final results = ChatController.followUpResults(
        [
          {'id': 't1', 'name': 'start_demarche', 'input': <String, dynamic>{}},
          {'id': 't2', 'name': 'get_notes', 'input': <String, dynamic>{}},
        ],
        [
          {'tool_use_id': 't2', 'content': 'Aucune note trouvée.'}
        ],
      );
      expect(results.map((r) => r['tool_use_id']), ['t1', 't2']);
      expect(results.first['content'], contains('Action enregistrée'));
      expect(results.last['content'], 'Aucune note trouvée.');
    });

    test('une action identique est reconnue, une différente non', () {
      expect(ChatController.isSameAction(_note('a'), _note('b')), isTrue);
      expect(
        ChatController.isSameAction(_note('a'), _note('b', content: 'autre')),
        isFalse,
      );
    });
  });
}
