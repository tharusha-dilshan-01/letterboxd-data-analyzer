async function loadMovies(filters, title) {
    const params = new URLSearchParams(filters);

    const response = await fetch(`/api/movies/?${params}`);

    if (!response.ok) {
        throw new Error("Failed to load movies");
    }

    const movies = await response.json();

    const movieGrid = document.getElementById("movieGrid");
    const moviesTitle = document.getElementById("moviesTitle");

    moviesTitle.textContent = `${title} (${movies.length})`;
    movieGrid.innerHTML = "";

    movies.forEach(movie => {
        const card = document.createElement("div");
        card.className = "movie-card";

        const poster = document.createElement("img");

        poster.src = movie.poster_path
            ? `https://image.tmdb.org/t/p/w342${movie.poster_path}`
            : "https://placehold.co/342x513?text=No+Poster";

        poster.alt = movie.name;

        const name = document.createElement("h3");
        name.textContent = movie.name;

        const year = document.createElement("p");
        year.textContent = movie.year ?? "Unknown year";

        card.append(poster, name, year);
        movieGrid.appendChild(card);
    });
}


function loadMoviesByRating(rating) {
    return loadMovies(
        { rating: rating },
        `Movies rated ${rating} stars`
    );
}


async function loadRatingChart() {

    // Request rating statistics from the backend
    const response = await fetch("/api/stats/ratings");

    if (!response.ok) {
        throw new Error("Failed to load rating statistics");
    }

    const data = await response.json();

    // Extract ratings and movie counts
    const ratings = data.map(item => item.rating);
    const totals = data.map(item => item.total);

    // Create the chart
    new Chart(document.getElementById("ratingChart"), {
        type: "bar",

        data: {
            labels: ratings,
            datasets: [{
                label: "Number of Movies",
                data: totals,
                backgroundColor: "#00c030",
                borderRadius: 5
            }]
        },

        options: {
            responsive: true,
            maintainAspectRatio: false,

            scales: {
                x: {
                    title: {
                        display: true,
                        text: "Rating"
                    }
                },
                y: {
                    beginAtZero: true,
                    title: {
                        display: true,
                        text: "Number of Movies"
                    },
                    ticks: {
                        precision: 0
                    }
                }
            },

            onClick: (event, elements) => {
                if (elements.length > 0) {
                    const index = elements[0].index;
                    const rating = ratings[index];

                    loadMoviesByRating(rating).catch(console.error);
                }
            }
        }

    });

}


let yearChart;

async function loadYearChart(grouping = "year") {

    const response = await fetch(
        `/api/stats/years?group_by=${grouping}`
    );

    if (!response.ok) {
        throw new Error("Failed to load release-year statistics");
    }

    const data = await response.json();

    const labels = data.map(item =>
        grouping === "decade"
            ? `${item.period}s`
            : item.period
    );

    const totals = data.map(item => item.total);

    // Remove the previous chart before creating another
    if (yearChart) {
        yearChart.destroy();
    }

    yearChart = new Chart(
        document.getElementById("yearChart"),
        {
            type: "bar",

            data: {
                labels: labels,
                datasets: [{
                    label: "Number of Movies",
                    data: totals,
                    backgroundColor: "#00c030",
                    borderRadius: 5
                }]
            },

            options: {
                responsive: true,
                maintainAspectRatio: false,

                scales: {
                    x: {
                        title: {
                            display: true,
                            text: grouping === "year" ? "Release Year" : "Decade"
                        }
                    },
                    y: {
                        beginAtZero: true,
                        ticks: {
                            precision: 0
                        }
                    }
                },

                onClick: (event, elements) => {
                    if (elements.length > 0) {
                        const index = elements[0].index;
                        const period = data[index].period;

                        if (grouping === "year") {
                            loadMovies(
                                { year: period },
                                `Movies released in ${period}`
                            ).catch(console.error);
                        } else {
                            loadMovies(
                                { decade: period },
                                `Movies released in the ${period}s`
                            ).catch(console.error);
                        }
                    }
                }
            }
        }
    );
}


const yearToggle = document.getElementById("yearToggle");
const decadeToggle = document.getElementById("decadeToggle");

yearToggle.addEventListener("click", () => {
    yearToggle.classList.add("active");
    decadeToggle.classList.remove("active");

    loadYearChart("year").catch(console.error);
});

decadeToggle.addEventListener("click", () => {
    decadeToggle.classList.add("active");
    yearToggle.classList.remove("active");

    loadYearChart("decade").catch(console.error);
});

// Load both charts when the page opens
loadRatingChart().catch(console.error);
loadYearChart().catch(console.error);