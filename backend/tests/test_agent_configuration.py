from graph import intent
from graph.assistant_graph import _load_graph_definition
from skills.registry import intent_catalog, load_skills


def test_static_graph_declares_valid_node_references():
    definition = _load_graph_definition()
    node_ids = {node["id"] for node in definition["nodes"]}

    assert definition["entry_point"] in node_ids
    for edge in definition["edges"]:
        assert edge["from"] in node_ids
        assert edge["to"] in node_ids | {"__end__"}
    for edge in definition["conditional_edges"]:
        assert edge["from"] in node_ids
        assert set(edge["paths"].values()) <= node_ids | {"__end__"}


def test_each_routed_intent_has_a_versioned_skill():
    skills = load_skills()
    skill_intents = {skill.intent for skill in skills}

    assert skill_intents == set(intent.INTENT_TO_ACTION) - {"chat"}
    assert all(skill.version for skill in skills)
    assert all(skill.intent in intent_catalog() for skill in skills)


def test_intent_classifier_includes_the_runtime_skill_catalog(monkeypatch):
    observed_prompt = {}

    def fake_classifier(schema, prompt):
        observed_prompt["prompt"] = prompt
        return type("Classification", (), {"intent": "chat"})()

    monkeypatch.setattr(intent, "invoke_structured_with_fallback", fake_classifier)
    intent._llm_intent("hello")

    assert "email_summary" in observed_prompt["prompt"]
    assert "skill v1.0.0" in observed_prompt["prompt"]
