WITH activity AS
(
    SELECT repo_name, number, created_at, action, event_type, actor_login, comment_id
    FROM github_events
    WHERE repo_name IN (
        'pandas-dev/pandas', 'scikit-learn/scikit-learn', 'numpy/numpy', 'scipy/scipy',
        'apache/airflow', 'microsoft/TypeScript', 'vercel/next.js', 'facebook/react',
        'angular/angular', 'nodejs/node', 'spring-projects/spring-boot',
        'spring-projects/spring-framework', 'elastic/elasticsearch', 'gradle/gradle',
        'godotengine/godot', 'opencv/opencv', 'protocolbuffers/protobuf', 'llvm/llvm-project',
        'rust-lang/rust', 'golang/go', 'kubernetes/kubernetes', 'grafana/grafana',
        'docker/compose', 'huggingface/transformers'
    )
    AND created_at >= '2024-10-01' AND created_at < '2025-10-01'
    AND event_type IN ('IssuesEvent', 'IssueCommentEvent', 'PushEvent')
),
pushes AS
(
    SELECT repo_name, actor_login, min(created_at) AS first_push
    FROM activity
    WHERE event_type = 'PushEvent'
    GROUP BY repo_name, actor_login
),
opened AS
(
    SELECT repo_name, number, argMin(actor_login, created_at) AS author
    FROM activity
    WHERE event_type = 'IssuesEvent' AND action = 'opened'
      AND created_at >= '2025-01-01'
    GROUP BY repo_name, number
)
SELECT repo_name AS repo, number, created_at AS event_time,
       if(event_type = 'IssuesEvent', toString(action), 'comment') AS event,
       comment_id,
       toUInt8(actor_login != author AND first_push > toDateTime(0)
               AND first_push < created_at) AS prior_pusher
FROM activity
INNER JOIN opened USING (repo_name, number)
LEFT JOIN pushes USING (repo_name, actor_login)
WHERE (event_type = 'IssuesEvent' AND action IN ('opened', 'closed', 'reopened'))
   OR (event_type = 'IssueCommentEvent' AND action = 'created'
       AND NOT endsWith(actor_login, '[bot]'))
ORDER BY repo, number, event_time
FORMAT CSVWithNames
