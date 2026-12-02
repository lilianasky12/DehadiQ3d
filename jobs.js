(function () {
    "use strict";
    var search = document.getElementById("jobSearch");
    var category = document.getElementById("jobCategoryFilter");
    var cards = Array.prototype.slice.call(document.querySelectorAll(".job-list-card"));
    var count = document.getElementById("jobResultCount");
    var empty = document.getElementById("noJobResults");

    function applyFilters() {
        var query = (search.value || "").trim().toLowerCase();
        var selected = category.value;
        var visible = 0;
        cards.forEach(function (card) {
            var text = card.dataset.title + " " + card.dataset.area;
            var show = text.indexOf(query) !== -1 && (!selected || card.dataset.category === selected);
            card.hidden = !show;
            if (show) visible += 1;
        });
        count.textContent = visible + " job" + (visible === 1 ? "" : "s");
        empty.hidden = visible !== 0;
    }
    search.addEventListener("input", applyFilters);
    category.addEventListener("change", applyFilters);
    document.getElementById("clearJobFilters").addEventListener("click", function () {
        search.value = ""; category.value = ""; applyFilters();
    });
    applyFilters();
})();
