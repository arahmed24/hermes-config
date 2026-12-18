---
name: "re-route-notification-delivery"
description: "Re-route or move notification/alert delivery (cron jobs, digests, deal alerts) to a different chat or Telegram forum topic."
---

# Re-route notification delivery to a new chat or topic

Trigger: user asks to "move" an existing automated notification (daily alert, digest, deal scan) — or its "future notifications" — to a different chat or forum topic.

## Steps

0. Diagnose before re-routing: an alert in the wrong place is often an AD-HOC re-post (a prior session was asked to forward a specific output somewhere), not a job-level change. Check the job's `deliver` field in `~/.hermes/cron/jobs.json` plus `logs/agent.log` (`delivered to <target>` lines) and the inbound log for a forwarding request. If `deliver` is untouched and a forward-request exists, no re-route is needed — just confirm the standing route is unchanged and commit to not re-posting there again. Only proceed with steps 1–6 when the job's delivery itself is wrong.
1. Resolve the target's chat id and forum topic id. Grep memory for the topic name; session-archive filenames carry the authoritative `topic_<id>` (pattern `agent_main_telegram_group_<chatId>_topic_<id>`). Do not enumerate topics via the Bot API — getChat/getForumTopics do not return this bot's forum topic list.
   Done when: you can state the chat id + topic id with a source (archive or memory), not a guess.
2. Verify the delivery address format against an existing job that already delivers to the same group and shows lastDelivered=true (pattern `<chatId>:topic:<id>`).
   Done when: the address you are about to set is one a live job has proven working.
3. Update the automation: set delivery to the new address, rewrite the payload for any new behavior the request adds (extra scans, filters), keep existing side channels (e.g. email) unless the user asked to drop them, and update the job name/description to match.
   Done when: the update response confirms the new delivery address and next run time.
4. Re-post the in-flight item: send today's alert in full to the new topic with `tools/tg.py send <chatId> <topicId> "<message>"`. "Move this" means the message the user is replying to too, not only future runs.
   Done when: the send returns True and the re-posted alert is visible in the new topic.
5. Persist the standing arrangement: add a `##` section to `MEMORY.md` (delivery address, job id, side channels) and an entry in `memory/<date>.md` (what changed, why, id mappings). Read each file in full before an anchored edit — the injected project context may be truncated; anchor on text you actually read.
   Done when: both files contain the new delivery route, and any stored topic-id mapping line is updated in place rather than duplicated.
6. Send one consolidated reply (no mid-task status): where notifications land now and from when, that today's alert was re-posted, that side channels are unchanged (offer to remove them), plus one interaction caveat if any.
   Done when: the user can answer "where do these land now" from your reply without asking.

## Pitfalls

- Group topics are mention-gated: a bare message in the topic does not wake the bot. If the user will interact there, add one line about @mentioning or replying in the final reply.
- Distinguish sibling jobs: if another job already posts to a different topic in the same group, leave it alone — "move this" refers only to the message the user replied to.
- The topic-id mapping lives in `MEMORY.md` (one line listing known topic ids per group). When a routing change reveals a new or corrected id, fix that line.
