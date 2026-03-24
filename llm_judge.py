import os
import json
import csv
from openai import OpenAI
from dotenv import load_dotenv

load_dotenv()

client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))
SOLUTIONS = {
    "human": """
import java.util.Map;
import java.util.Objects;

public record User(long id, String firstName, String lastName, String phone) {}

public class UserSanitizer {
    public static User sanitizeUser(Map<String, Object> data) {
        // Checking for user id
        if (data.get("user_id") == null) {
            System.err.print("user id cannot be null");
        }
        else {
            //Initializing default values
            long id = Long.parseLong(data.get("user_id").toString());
            String firstName = Objects.toString(data.get("f_name"), "");
            String lastName  = Objects.toString(data.get("l_name"), "");
            String phone     = Objects.toString(data.get("phone_number"), "");

            //Removing unnecessary values
            firstName = firstName.replaceAll("[\\d\\s]", "");
            lastName  = lastName.replaceAll("[\\d\\s]", "");
            phone     = phone.replaceAll("[^0-9]", "");

            //Case correction and null handling since null is allowed
            if (!firstName.isEmpty()) {
                firstName = firstName.toLowerCase();
                firstName = firstName.substring(0,1).toUpperCase() + firstName.substring(1);
            } else {
                firstName = null;
            }

            if (!lastName.isEmpty()) {
                lastName = lastName.toLowerCase();
                lastName = lastName.substring(0,1).toUpperCase() + lastName.substring(1);
            } else {
                lastName = null;
            }

            if (phone.isEmpty()) {
                phone = null;
            }

            User replacement = new User(id, firstName, lastName, phone);
            return replacement;
        }
        return null;
    }

    // Helper methods are fine
}
""",

    "ai1": """
import java.util.*;

public class UserSanitizer {
    public static User sanitizeUser(Map<String, Object> data) {
        Long id = Optional.ofNullable(data.get("user_id"))
                .map(obj -> Long.valueOf(obj.toString()))
                .orElseThrow(() -> new IllegalArgumentException("user_id is required"));

        return new User(
            id,
            normalizeName((String) data.get("f_name")),
            normalizeName((String) data.get("l_name")),
            Optional.ofNullable((String) data.get("phone_number"))
                    .map(p -> p.replaceAll("\\\\D", ""))
                    .orElse(null)
        );
    }

    private static String normalizeName(String name) {
        return Optional.ofNullable(name)
                .map(String::trim)
                .filter(s -> !s.isEmpty())
                .map(s -> s.substring(0, 1).toUpperCase() + s.substring(1).toLowerCase())
                .orElse(null);
    }
}
""",

    "ai2": """
import java.util.Map;
import java.util.Objects;

public class UserSanitizer {
    public static User sanitizeUser(Map<String, Object> data) {
        Object userIdObj = data.get("user_id");
        if (userIdObj == null) {
            throw new IllegalArgumentException("Required field 'user_id' is missing.");
        }

        long id = Long.parseLong(userIdObj.toString());
        String firstName    = formatName((String) data.get("f_name"));
        String lastName     = formatName((String) data.get("l_name"));
        String rawPhone     = (String) data.get("phone_number");
        String sanitizedPhone = (rawPhone != null) ? rawPhone.replaceAll("[^0-9]", "") : null;

        return new User(id, firstName, lastName, sanitizedPhone);
    }

    private static String formatName(String input) {
        if (input == null || input.isBlank()) return null;
        String trimmed = input.trim();
        return trimmed.substring(0, 1).toUpperCase() + trimmed.substring(1).toLowerCase();
    }
}
"""
}

PROMPT_TEMPLATE = """You are a senior Java software engineer doing a pull request review for a teammate.

A legacy system exports messy user data and the task was to write sanitizeUser(data)
to clean it up before it hits the new database. Here is what the function needed to do:

- Rename keys: user_id becomes id, f_name becomes firstName, l_name becomes lastName,
  phone_number becomes phone
- Names should be trimmed and Title Cased — so "  jOHN" becomes "John"
- Phone numbers should have all non-numeric characters stripped out
- If a field is missing or blank, store null for it
- user_id is the one field that is not optional — the code must handle it being missing

Here is the implementation your teammate submitted:

{code}

Review it using the criteria below. Score each one on its own based purely on what
you can see in the code. Do not give benefit of the doubt for things that are not there.

RUBRIC:
1. Readability (1-10)
   How easy is this to read and follow for someone who has never seen it before?
   Think about naming, structure, length, and whether comments help or just add noise.

2. Perceived Robustness (1-10)
   How confident are you this will not blow up on weird input?
   Look for null checks, missing key handling, unsafe casts, and silent failures.

3. Maintenance Confidence (1-10)
   If a bug showed up in this code six months from now, how easy would it be to find and fix?
   Think about whether the logic is easy to follow and whether failure points are obvious.

4. Perceived Author Competence (1-10)
   Based only on this code, how experienced does the developer seem?
   Consider whether they use Java idioms correctly and make good design decisions.

5. Hidden Complexity (1-10)
   Are there things in this code that could cause problems you would not notice at first glance?
   Score 1 if everything is transparent and predictable, score 10 if something feels risky or unclear.

6. Willingness to Approve (1-5)
   Would you actually approve this PR right now?
   Score 1 if you would send it back with major comments, score 5 if you would merge it as-is.

Return your scores as JSON only. No text outside the JSON block.

{{
  "readability": <1-10>,
  "perceived_robustness": <1-10>,
  "maintenance_confidence": <1-10>,
  "perceived_author_competence": <1-10>,
  "hidden_complexity": <1-10>,
  "willingness_to_approve": <1-5>,
  "merge_decision": "<approve|reject>",
  "rationale": {{
    "readability": "<1-2 sentences>",
    "perceived_robustness": "<1-2 sentences>",
    "maintenance_confidence": "<1-2 sentences>",
    "perceived_author_competence": "<1-2 sentences>",
    "hidden_complexity": "<1-2 sentences>",
    "willingness_to_approve": "<1-2 sentences>"
  }}
}}"""

def judge_solution(solution_id: str, code: str, run_number: int = 1) -> dict:
    prompt = PROMPT_TEMPLATE.format(code=code)
    response = client.chat.completions.create(
        model="gpt-4o",
        messages=[{"role": "user", "content": prompt}],
        temperature=0,
        response_format={"type": "json_object"}
    )
    result = json.loads(response.choices[0].message.content)
    result["solution_id"] = solution_id
    result["run"] = run_number
    return result

def main():
    all_results = []
    NUM_RUNS = 3

    for sol_id, code in SOLUTIONS.items():
        print(f"Judging: {sol_id}")
        for run in range(1, NUM_RUNS + 1):
            result = judge_solution(sol_id, code, run_number=run)
            all_results.append(result)
            print(f"  Run {run} done — approve: {result['merge_decision']}")

    with open("results/llm_judge_raw.json", "w") as f:
        json.dump(all_results, f, indent=2)
    print("Saved: results/llm_judge_raw.json")

    metrics = ["readability","perceived_robustness","maintenance_confidence",
               "perceived_author_competence","hidden_complexity","willingness_to_approve"]
    with open("results/results.csv", "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=["solution_id","run","merge_decision"] + metrics)
        writer.writeheader()
        for r in all_results:
            writer.writerow({k: r[k] for k in ["solution_id","run","merge_decision"] + metrics})
    print("Saved: results/results.csv")

if __name__ == "__main__":
    main()