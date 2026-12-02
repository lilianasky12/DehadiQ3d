(function () {
    "use strict";
    var search = document.getElementById("workerSearch");
    var skill = document.getElementById("workerSkillFilter");
    var experience = document.getElementById("workerExperienceFilter");
    var cards = Array.prototype.slice.call(document.querySelectorAll(".directory-card"));
    var count = document.getElementById("workerResultCount");
    var empty = document.getElementById("noWorkerResults");

    function applyFilters() {
        var query = (search.value || "").trim().toLowerCase();
        var selectedSkill = skill.value;
        var minExperience = Number(experience.value || 0);
        var visible = 0;
        cards.forEach(function (card) {
            var matchesText = (card.dataset.name + " " + card.dataset.area).indexOf(query) !== -1;
            var matchesSkill = !selectedSkill || card.dataset.skill === selectedSkill;
            var matchesExperience = Number(card.dataset.experience) >= minExperience;
            var show = matchesText && matchesSkill && matchesExperience;
            card.hidden = !show;
            if (show) visible += 1;
        });
        count.textContent = visible + " sample profile" + (visible === 1 ? "" : "s");
        empty.hidden = visible !== 0;
    }
    [search, skill, experience].forEach(function (field) {
        field.addEventListener(field.tagName === "INPUT" ? "input" : "change", applyFilters);
    });
    document.getElementById("clearWorkerFilters").addEventListener("click", function () {
        search.value = ""; skill.value = ""; experience.value = ""; applyFilters();
    });
    applyFilters();
})();
