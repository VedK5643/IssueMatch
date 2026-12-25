const el = id => document.getElementById(id)
const chosen = new Set(["Python", "pandas", "SQL", "FastAPI"])
const focusSkills = new Set()
const saved = new Set(JSON.parse(localStorage.getItem("saved") || "[]"))
const hidden = new Set(JSON.parse(localStorage.getItem("hidden") || "[]"))
let working = JSON.parse(localStorage.getItem("working") || "{}")
let visitor = localStorage.getItem("visitor")
let options
let latest = 0

function setTheme(theme) {
    document.documentElement.dataset.theme = theme
    const label = theme === "dark" ? "Switch to light mode" : "Switch to dark mode"
    el("theme").title = label
    el("theme").setAttribute("aria-label", label)
}

setTheme(document.documentElement.dataset.theme)
el("theme").onclick = () => {
    const theme = document.documentElement.dataset.theme === "dark" ? "light" : "dark"
    setTheme(theme)
    localStorage.setItem("theme", theme)
}
systemTheme.onchange = event => {
    if (!localStorage.getItem("theme")) setTheme(event.matches ? "dark" : "light")
}

function icon(name) {
    const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg")
    const use = document.createElementNS(svg.namespaceURI, "use")
    use.setAttribute("href", "#" + name)
    svg.setAttribute("aria-hidden", "true")
    svg.append(use)
    return svg
}

function element(tag, text, style) {
    const item = document.createElement(tag)
    item.textContent = text
    if (style) item.className = style
    return item
}

async function api(path, data) {
    let response
    if (data === undefined) {
        response = await fetch(path)
    } else {
        response = await fetch(path, {
            method: "POST",
            headers: {"Content-Type":"application/json"},
            body: JSON.stringify(data)
        })
    }
    const result = await response.json()
    if (!response.ok) throw Error(typeof result.detail === "string" ? result.detail : "Check the selected skills.")
    return result
}

function note(text) {
    el("notice").textContent = text
}

function showProfile() {
    const chips = el("chips")
    chips.replaceChildren()
    for (const skill of chosen) {
        const chip = element("span", "", "chip")
        const pick = element("button", skill)
        pick.title = "Toggle focus on " + skill
        const remove = element("button", "×")
        remove.setAttribute("aria-label", "Remove " + skill)
        const selected = focusSkills.has(skill)
        pick.setAttribute("aria-pressed", selected)
        chip.classList.toggle("active", selected)
        pick.onclick = () => {
            if (selected) focusSkills.delete(skill)
            else focusSkills.add(skill)
            showProfile()
            chips.children[[...chosen].indexOf(skill)].firstChild.focus()
        }
        remove.onclick = () => {
            chosen.delete(skill)
            focusSkills.delete(skill)
            showProfile()
        }
        chip.append(pick, remove)
        chips.append(chip)
    }
    el("focus").textContent = chosen.size ? "Select a skill to narrow your search." : ""
    if (focusSkills.size) el("focus").textContent = "Focusing on " + [...focusSkills].join(", ")
    el("profileNote").textContent = chosen.size ? chosen.size + (chosen.size === 1 ? " skill selected" : " skills selected") : "Add or import skills to get started."
    note("")
    if (el("explore").classList.contains("selected")) {
        latest++
        el("heading").textContent = "Suggested issues"
        el("help").textContent = "Select Find matches to update your results."
        if (!chosen.size) {
            el("help").textContent = "Add a skill to see matching issues."
            el("result").replaceChildren()
            el("count").textContent = ""
        }
    }
}

el("add").onsubmit = event => {
    event.preventDefault()
    if (!options) return note("Wait for the catalogue to load, then try again.")
    const typed = el("skill").value.trim().toLowerCase()
    const skill = options.skills.find(name => name.toLowerCase() === typed)
    if (!skill) return note("Select a skill from the list or import several at once.")
    if (chosen.size >= 100) return note("Choose up to 100 skills.")
    chosen.add(skill)
    el("skill").value = ""
    showProfile()
}

el("clear").onclick = () => {
    chosen.clear()
    focusSkills.clear()
    el("skill").value = ""
    showProfile()
}

el("upload").onclick = () => {
    el("parseStatus").textContent = ""
    el("dialog").showModal()
}

el("close").onclick = () => el("dialog").close()
el("dialog").onclose = () => {
    el("paste").value = ""
    el("file").value = ""
    el("handle").value = ""
}

async function readSkills(body, format) {
    const response = await fetch("/parse?extension=" + encodeURIComponent(format), {method:"POST", body})
    const names = await response.json()
    if (!response.ok) throw Error(names.detail)
    return names
}

async function githubSkills(input) {
    const handle = input.replace(/^@|^(https?:\/\/)?(www\.)?github\.com\//i, "").replace(/\/$/, "")
    if (!/^[a-zA-Z0-9-]{1,39}$/.test(handle)) throw Error("Enter a GitHub username or profile link.")

    const url = "https://api.github.com/users/" + handle + "/repos?sort=pushed&per_page=30"
    let response
    try {
        response = await fetch(url, {signal: AbortSignal.timeout(8000)})
    } catch {
        return api("/profile", handle)
    }
    if (response.status === 404) throw Error("GitHub username not found.")
    if (!response.ok) return api("/profile", handle)

    const repos = await response.json()
    const terms = []
    for (const repo of repos) {
        if (!repo.fork) terms.push(repo.language, ...(repo.topics || []))
    }
    return readSkills(terms.join(", "), "txt")
}

async function importSkills(body, format) {
    el("parseStatus").textContent = "Checking skills…"
    try {
        const names = format === "github" ? await githubSkills(body) : await readSkills(body, format)
        if (!el("dialog").open) return
        if (!names.length && format === "github") throw Error("No matching skills in recent public repositories. Try pasting your skills.")
        if (!names.length) throw Error("No supported skills found. Try a shorter list or add them manually.")
        if (names.length > 100) throw Error("Please narrow the list to 100 skills.")
        chosen.clear()
        focusSkills.clear()
        names.forEach(skill => chosen.add(skill))
        showProfile()
        el("profileNote").textContent = "Review the skills we found before searching."
        el("dialog").close()
    } catch (error) {
        el("parseStatus").textContent = error.message
    }
}

el("read").onclick = () => importSkills(el("paste").value, "txt")
el("github").onsubmit = async event => {
    event.preventDefault()
    el("lookup").disabled = true
    await importSkills(el("handle").value.trim(), "github")
    el("lookup").disabled = false
}
el("file").onchange = () => {
    const file = el("file").files[0]
    if (file) importSkills(file, file.name.split(".").pop().toLowerCase())
}

async function record(action, ids) {
    if (!visitor) return
    await api("/activity", {visitor, action, ids})
}

el("sharing").checked = Boolean(visitor)
el("sharing").onchange = async () => {
    if (el("sharing").checked) {
        visitor = crypto.randomUUID()
        localStorage.setItem("visitor", visitor)
    } else {
        try {
            await record("forget", [])
            localStorage.removeItem("visitor")
            visitor = null
            working = {}
            localStorage.removeItem("working")
        } catch {
            el("sharing").checked = true
            return note("Could not remove activity. Please try again.")
        }
    }
    load(el("saved").classList.contains("selected"))
}

function card(issue, isSaved) {
    const article = document.createElement("article")
    const meta = element("div", "", "meta")
    const save = element("button", "", "bookmark icon")
    save.append(icon("bookmark"))
    save.setAttribute("aria-label", "Save " + issue.title)
    function updateSave() {
        save.title = saved.has(issue.id) ? "Remove from saved" : "Save issue"
        save.setAttribute("aria-pressed", saved.has(issue.id))
        el("savedCount").textContent = saved.size
    }
    updateSave()
    save.onclick = () => {
        if (saved.has(issue.id)) saved.delete(issue.id)
        else if (saved.size < 100) saved.add(issue.id)
        else return note("You can save up to 100 issues.")
        localStorage.setItem("saved", JSON.stringify([...saved]))
        updateSave()
        if (isSaved) load(true)
    }
    meta.append(icon("repo"), element("span", issue.repo, "repo"), element("span", "#" + issue.url.split("/").pop()), save)
    const tags = element("div", "", "tags")
    tags.append(element("span", issue.beginner ? "Good first issue" : "Help wanted", issue.beginner ? "label" : "label help"))
    tags.append(element("span", issue.task === "Feature" ? "Feature or other" : issue.task, "tag kind"))
    const matched = isSaved ? issue.tags : issue.matched
    for (const name of matched) tags.append(element("span", name, "tag"))
    article.append(meta, element("h3", issue.title), tags)
    if (issue.other?.length) article.append(element("p", "Also mentions " + issue.other.join(", "), "small"))
    const updated = new Date(issue.updated).toLocaleDateString("en-GB", {day:"numeric",month:"short",year:"numeric",timeZone:"UTC"})
    const info = element("div", "", "info")
    const comments = element("span", issue.comments + (issue.comments === 1 ? " comment" : " comments"))
    comments.prepend(icon("comments"))
    info.append(element("span", "Updated " + updated), comments)
    article.append(info)
    if (issue.working) article.append(element("p", "Someone else marked this in progress on IssueMatch.", "small"))
    const tips = {
        Docs: "Find the page in the repository and check the example against the current version.",
        Tests: "Run the closest existing test, then write one small case for the missing behaviour.",
        Bug: "Reproduce the problem on the latest version before proposing a change.",
        Feature: "Read the latest comments and identify the smallest change the project wants."
    }
    const details = element("details","")
    details.append(element("summary","How to start"),element("p",tips[issue.task],"small"))
    const guide = element("a","See the contribution guide","small")
    guide.append(icon("external"))
    guide.href = "https://github.com/" + issue.repo + "#readme"
    guide.target = "_blank"
    guide.rel = "noopener noreferrer"
    details.append(guide)
    if (visitor && !options.stale) {
        const rating = element("div","Would you try this?","inline small")
        for (const action of ["useful","unsuitable"]) {
            const vote = element("button",action === "useful" ? "Yes" : "No","link")
            vote.onclick = async () => {
                try {
                    await record(action, [issue.id])
                    rating.textContent = "Feedback recorded."
                } catch {
                    note("Could not save feedback. Please try again.")
                }
            }
            rating.append(vote)
        }
        details.append(rating)
    }
    const buttons = element("div", "", "actions")
    const link = element("a", "View on GitHub")
    link.append(icon("external"))
    link.href = issue.url
    link.dataset.umamiEvent = "issue-click"
    link.target = "_blank"
    link.rel = "noopener noreferrer"
    buttons.append(details)
    if (!isSaved) {
        const dismiss = element("button", "Dismiss", "dismiss")
        dismiss.onclick = () => {
            if (hidden.size >= 100) hidden.delete(hidden.values().next().value)
            hidden.add(issue.id)
            localStorage.setItem("hidden", JSON.stringify([...hidden]))
            load(false)
        }
        buttons.append(dismiss)
    }
    if (visitor && !options.stale) {
        const started = element("button", "")
        function updateState() {
            const on = working[issue.id] > Date.now()
            started.textContent = on ? "Stop working" : "I'm working on this"
            started.classList.toggle("on", on)
        }
        updateState()
        started.onclick = async () => {
            const on = working[issue.id] > Date.now()
            try {
                await record(on ? "stop" : "working", [issue.id])
            } catch {
                return note("Could not update your work status. Please try again.")
            }
            working[issue.id] = on ? 0 : Date.now() + 48*3600000
            localStorage.setItem("working", JSON.stringify(working))
            updateState()
        }
        buttons.append(started)
    }
    buttons.append(link)
    article.append(buttons)
    return article
}

async function load(isSaved, fromSearch = false) {
    const request = ++latest
    const result = el("result")
    const active = focusSkills.size ? [...focusSkills] : [...chosen]
    el("saved").classList.toggle("selected", isSaved)
    el("explore").classList.toggle("selected", !isSaved)
    el("saved").setAttribute("aria-pressed", isSaved)
    el("explore").setAttribute("aria-pressed", !isSaved)
    if (!active.length && !isSaved) {
        showProfile()
        return note("Add at least one skill first.")
    }
    el("heading").textContent = isSaved ? "Saved issues" : "Suggested issues"
    el("help").textContent = ""
    if (!result.children.length) result.textContent = "Loading…"
    note("")
    try {
        let rows
        if (isSaved) {
            rows = await api("/saved?ids=" + [...saved].join(","))
        } else {
            rows = await api("/recommend", {
                skills: active, beginner: el("beginner").checked, task: el("task").value,
                skip: [...hidden], visitor
            })
        }
        if (request !== latest) return
        result.replaceChildren()
        el("count").textContent = rows.length
        let help = ""
        if (isSaved) help = "Saved in this browser. Only issues in the current catalogue are shown."
        if (options.stale && !isSaved) help = "Older snapshot. Check GitHub for current availability. Shared activity is paused."
        el("help").textContent = help
        for (const row of rows) result.append(card(row, isSaved))
        if (!rows.length) {
            const empty = element("div", "", "empty")
            empty.append(element("h3",isSaved ? "No current saves" : "No matches in this snapshot"))
            if (isSaved) {
                empty.append(element("p","Save an issue from Explore to keep it here."))
            } else {
                empty.append(element("p","Try a different focus, restore dismissed issues or widen the filters."))
                const more = element("button","Include help wanted and all task types","link")
                more.onclick = () => {
                    el("beginner").checked = false
                    el("task").value = "Any"
                    load(false)
                }
                empty.append(more)
            }
            result.append(empty)
        }
        if (!isSaved && !options.stale && rows.length && visitor) {
            record("view",rows.map(row => row.id)).catch(() => note("Could not record shared activity."))
        }
    } catch {
        if (request !== latest) return
        el("count").textContent = ""
        result.textContent = "Could not load issues. Please try again."
        return
    }
    if (fromSearch && window.umami?.track) {
        window.umami.track("search")
        for (const skill of active) window.umami.track("search-skill", {skill})
    }
}

el("find").onclick = () => {
    load(false, true)
    if (chosen.size && window.innerWidth <= 740) el("feed").scrollIntoView()
}
el("task").onchange = el("beginner").onchange = () => load(false)
el("saved").onclick = () => load(true)
el("explore").onclick = () => load(false)
el("restore").onclick = () => {
    hidden.clear()
    localStorage.removeItem("hidden")
    load(false)
}

async function start() {
    options = await api("/options")
    for (const skill of options.skills) el("options").append(element("option", skill))
    el("savedCount").textContent = saved.size
    const date = new Date(options.collected).toLocaleDateString("en-GB", {day:"numeric",month:"short",year:"numeric",timeZone:"UTC"})
    el("date").textContent = "Updated " + date
    el("summary").textContent = "Explore " + options.total.toLocaleString("en-US") + " issues across " + options.repos + " repositories."
    showProfile()
    el("profileNote").textContent = "Try these skills or import your own."
    load(false)
}
start().catch(() => note("Could not load the catalogue. Reload to try again."))
